#!/usr/bin/env python3
"""Compare SQLAlchemy metadata, SQL migrations, and the live PostgreSQL schema.

The check fails on new drift. Known legacy omissions are recorded in
``api/infra/schema_drift_baseline.json`` so they remain visible instead of
being silently accepted.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import json
import re
import sys
from collections.abc import Iterable
from pathlib import Path
from urllib.parse import unquote, urlparse

import asyncpg

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.core.config import settings
from app.core.db import Base


MODEL_MODULES = (
    "app.services.accounting.models",
    "app.services.access.models",
    "app.services.checklists.models",
    "app.services.agents.models",
    "app.services.inventory.models",
    "app.services.menu.models",
    "app.services.onboarding.models",
    "app.services.timesheet.models",
    "app.services.traces.models",
)
DEFAULT_BASELINE = Path(__file__).resolve().parents[1] / "infra" / "schema_drift_baseline.json"
# Infrastructure tables owned by the migration tooling, not the app schema.
IGNORED_TABLES = {"schema_migrations"}
CREATE_TABLE = re.compile(
    r"CREATE\s+TABLE(?:\s+IF\s+NOT\s+EXISTS)?\s+[\"']?([a-zA-Z_][a-zA-Z0-9_]*)",
    re.IGNORECASE,
)


def load_metadata() -> None:
    for module in MODEL_MODULES:
        importlib.import_module(module)


def migration_tables(sql_dir: Path) -> set[str]:
    names: set[str] = set()
    for path in sorted(sql_dir.glob("*.sql")):
        names.update(CREATE_TABLE.findall(path.read_text(encoding="utf-8")))
    return names


def connection_settings(database_url: str) -> dict:
    parsed = urlparse(database_url.replace("postgresql+asyncpg", "postgresql"))
    return {
        "host": parsed.hostname,
        "port": parsed.port,
        "user": parsed.username,
        "password": unquote(parsed.password or ""),
        "database": parsed.path.lstrip("/"),
    }


def _difference(current: Iterable[str], baseline: Iterable[str]) -> list[str]:
    return sorted(set(current) - set(baseline))


async def inspect_database(database_url: str) -> dict:
    connection = await asyncpg.connect(**connection_settings(database_url))
    try:
        tables = {
            row["table_name"]
            for row in await connection.fetch(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
            )
        }
        columns = {}
        tenant_columns = {}
        for table in tables:
            rows = await connection.fetch(
                "SELECT column_name, data_type, is_nullable "
                "FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = $1 "
                "ORDER BY ordinal_position",
                table,
            )
            columns[table] = {row["column_name"] for row in rows}
            for row in rows:
                if row["column_name"] == "restaurant_id":
                    tenant_columns[table] = {
                        "data_type": row["data_type"],
                        "nullable": row["is_nullable"] == "YES",
                    }
        fk_tables = {
            row["table_name"]
            for row in await connection.fetch(
                "SELECT conrelid::regclass::text AS table_name "
                "FROM pg_constraint "
                "WHERE contype = 'f' AND confrelid = 'restaurants'::regclass"
            )
        }
        return {
            "tables": tables,
            "columns": columns,
            "tenant_columns": tenant_columns,
            "restaurant_fk_tables": fk_tables,
        }
    finally:
        await connection.close()


def detect_drift(database: dict, sql_dir: Path) -> dict:
    orm_tables = set(Base.metadata.tables)
    live_tables = database["tables"] - IGNORED_TABLES
    migrated_tables = migration_tables(sql_dir)

    column_omissions = {}
    column_extras = {}
    for table in sorted(orm_tables & live_tables):
        orm_columns = {column.name for column in Base.metadata.tables[table].columns}
        live_columns = database["columns"][table]
        if live_columns - orm_columns:
            column_omissions[table] = sorted(live_columns - orm_columns)
        if orm_columns - live_columns:
            column_extras[table] = sorted(orm_columns - live_columns)

    tenant_tables = set(database["tenant_columns"]) - IGNORED_TABLES
    return {
        "live_only_tables": sorted(live_tables - orm_tables),
        "orm_only_tables": sorted(orm_tables - live_tables),
        "orm_tables_missing_from_migrations": sorted(orm_tables - migrated_tables),
        "column_omissions": column_omissions,
        "column_extras": column_extras,
        "tenant_tables_without_restaurant_fk": sorted(
            tenant_tables - database["restaurant_fk_tables"]
        ),
        "tenant_columns_not_bigint": sorted(
            table
            for table, spec in database["tenant_columns"].items()
            if spec["data_type"] != "bigint"
        ),
        "nullable_tenant_columns": sorted(
            table
            for table, spec in database["tenant_columns"].items()
            if spec["nullable"]
        ),
    }


def compare_to_baseline(drift: dict, baseline: dict) -> tuple[dict, dict]:
    new = {}
    resolved = {}
    for key, current in drift.items():
        expected = baseline.get(key, [])
        if isinstance(current, dict):
            current_items = {
                f"{table}:{column}"
                for table, columns in current.items()
                for column in columns
            }
            expected_items = {
                f"{table}:{column}"
                for table, columns in (expected.items() if isinstance(expected, dict) else ())
                for column in columns
            }
            extra = sorted(current_items - expected_items)
            gone = sorted(expected_items - current_items)
        else:
            extra = _difference(current, expected)
            gone = _difference(expected, current)
        if extra:
            new[key] = extra
        if gone:
            resolved[key] = gone
    return new, resolved


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--sql-dir", type=Path, default=API_ROOT / "infra" / "sql")
    parser.add_argument("--database-url", default=settings.admin_database_url)
    args = parser.parse_args()

    load_metadata()
    database = await inspect_database(args.database_url)
    drift = detect_drift(database, args.sql_dir)
    baseline = json.loads(args.baseline.read_text(encoding="utf-8")) if args.baseline.exists() else {}
    new_drift, resolved = compare_to_baseline(drift, baseline)

    if resolved:
        print("Baseline entries are now resolved and can be removed:")
        print(json.dumps(resolved, indent=2, sort_keys=True))

    if new_drift:
        print("New schema drift detected:", file=sys.stderr)
        print(json.dumps(new_drift, indent=2, sort_keys=True), file=sys.stderr)
        return 1

    print("No new schema drift detected.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
