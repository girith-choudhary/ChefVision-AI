#!/usr/bin/env python3
"""Audit every raw SQL string literal in api/app against the live DB schema.

Extracts text(...) call arguments via AST (joining adjacent literals),
substituting markers for dynamically concatenated parts, then checks every
qualified column reference (alias.column) and INSERT/RETURNING column lists
against the live database's information_schema.
"""
from __future__ import annotations

import ast
import asyncio
import argparse
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

import asyncpg

API_ROOT = Path(__file__).resolve().parents[1]
APP_DIR = API_ROOT / "app"
ENV_FILES = (API_ROOT / ".env", API_ROOT.parent.parent / ".env.local")

DYNAMIC = " __DYNAMIC_CHUNK__ "

KEYWORDS = {
    "select", "from", "where", "and", "or", "not", "null", "is", "in", "like",
    "true", "false", "as", "on", "join", "left", "right", "inner", "outer",
    "group", "order", "by", "limit", "offset", "case", "when", "then", "else",
    "end", "distinct", "count", "sum", "avg", "min", "max", "coalesce", "now",
    "current_timestamp", "returning", "insert", "into", "values", "update",
    "set", "delete", "exists", "between", "asc", "desc", "lower", "upper",
    "date_trunc", "interval", "cast", "concat", "greatest", "least", "width_bucket",
}


def collect_parts(node: ast.AST) -> str:
    """Join string constants inside a text() argument; mark dynamic parts."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return collect_parts(node.left) + DYNAMIC + collect_parts(node.right)
    if isinstance(node, ast.JoinedStr):  # f-strings
        return DYNAMIC.join(
            collect_parts(value) for value in node.values
        )
    return DYNAMIC


def extract_statements(path: Path) -> list[tuple[int, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: list[tuple[int, str]] = []

    class Visitor(ast.NodeVisitor):
        def visit_Call(self, node: ast.Call) -> None:
            if isinstance(node.func, ast.Name) and node.func.id == "text" and node.args:
                found.append((node.lineno, collect_parts(node.args[0])))
            elif isinstance(node.func, ast.Attribute) and node.func.attr == "text" and node.args:
                found.append((node.lineno, collect_parts(node.args[0])))
            self.generic_visit(node)

    Visitor().visit(tree)
    return [(line, sql) for line, sql in found if sql.strip()]


def resolve_chunk(chunk: str) -> tuple[dict[str, str], set[str]]:
    """Return (alias -> table, bare table names) for FROM/JOIN/INTO/UPDATE refs."""
    aliases: dict[str, str] = {}
    tables: set[str] = set()
    for match in re.finditer(
        r"\b(?:from|join|into|update)\s+([a-z_][a-z0-9_]*)"
        r"(?:\s+(?:as\s+)?([a-z_][a-z0-9_]*))?",
        chunk,
        re.IGNORECASE,
    ):
        table, alias = match.group(1).lower(), match.group(2)
        if table in KEYWORDS:
            continue
        tables.add(table)
        if alias and alias.lower() not in KEYWORDS:
            aliases[alias.lower()] = table
        aliases.setdefault(table, table)
    return aliases, tables


def check_statement(sql: str, live_columns: dict[str, set[str]]) -> list[str]:
    problems: list[str] = []
    # Split around dynamic markers: validate only literal chunks, but keep
    # alias context from the whole statement.
    aliases, _ = resolve_chunk(sql)
    chunks = [c for c in sql.split(DYNAMIC) if c.strip()]
    for chunk in chunks:
        # qualified refs: alias.column (skip function calls and keywords)
        for match in re.finditer(r"\b([a-z_][a-z0-9_]*)\.([a-z_][a-z0-9_]*)\b", chunk, re.IGNORECASE):
            alias, column = match.group(1).lower(), match.group(2).lower()
            if alias in KEYWORDS or column in KEYWORDS:
                continue
            table = aliases.get(alias)
            if table and table in live_columns and column not in live_columns[table]:
                problems.append(f"{alias}.{column} -> table '{table}' lacks column '{column}'")
        # INSERT INTO t (col, ...) lists
        for match in re.finditer(r"insert\s+into\s+([a-z_][a-z0-9_]*)\s*\(([^)]*)\)", chunk, re.IGNORECASE):
            table = match.group(1).lower()
            if table in live_columns:
                for column in match.group(2).split(","):
                    column = column.strip().lower()
                    if column and column not in live_columns[table] and column not in KEYWORDS:
                        problems.append(f"INSERT INTO {table}({column}) - column missing")
        # RETURNING col, ... lists (table = primary target)
        for match in re.finditer(r"returning\s+([^;]+?)(?:$|;)", chunk, re.IGNORECASE | re.DOTALL):
            for part in match.group(1).split(","):
                part = part.strip()
                column = part.split()[-1].lower() if part else ""
                column = re.sub(r"^.*\.", "", column)
                if column and column not in KEYWORDS and "," not in column:
                    covered = any(column in cols for cols in live_columns.values())
                    if not covered:
                        problems.append(f"RETURNING {column} - not a column of any referenced table")
    return problems


def _dotenv_value(key: str) -> str | None:
    value = None
    for env_path in ENV_FILES:
        if not env_path.exists():
            continue
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, _, raw_value = line.partition("=")
            if name.strip() == key:
                value = raw_value.strip().strip('"').strip("'")
    return value


def default_database_url() -> str:
    url = (
        os.environ.get("DATABASE_ADMIN_URL")
        or _dotenv_value("DATABASE_ADMIN_URL")
        or os.environ.get("DATABASE_URL")
        or _dotenv_value("DATABASE_URL")
    )
    if not url:
        raise SystemExit("DATABASE_ADMIN_URL (or DATABASE_URL) must point to Neon")
    return url


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", default=default_database_url())
    args = parser.parse_args()
    url = args.database_url.replace("postgresql+asyncpg", "postgresql")
    parsed = urlparse(url)
    conn_settings = {
        "host": parsed.hostname,
        "port": parsed.port,
        "user": parsed.username,
        "password": unquote(parsed.password or ""),
        "database": parsed.path.lstrip("/"),
        "ssl": "require" if (parsed.hostname or "").endswith("neon.tech") else None,
    }

    conn = await asyncpg.connect(**{k: v for k, v in conn_settings.items() if v is not None})
    try:
        rows = await conn.fetch(
            "SELECT table_name, column_name FROM information_schema.columns "
            "WHERE table_schema = 'public' ORDER BY table_name, ordinal_position"
        )
        live_columns: dict[str, set[str]] = {}
        for row in rows:
            live_columns.setdefault(row["table_name"], set()).add(row["column_name"])
    finally:
        await conn.close()

    total_issues = 0
    for path in sorted(APP_DIR.rglob("*.py")):
        try:
            statements = extract_statements(path)
        except SyntaxError as error:
            print(f"SKIP {path}: {error}")
            continue
        for line, sql in statements:
            for problem in check_statement(sql, live_columns):
                rel = path.relative_to(API_ROOT)
                print(f"{rel}:{line}: {problem}")
                total_issues += 1

    print(f"\n{total_issues} potential issue(s) across raw SQL statements.")
    return 0 if total_issues == 0 else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
