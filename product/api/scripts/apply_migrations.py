#!/usr/bin/env python3
"""Apply api/infra/sql migrations in order, recording them in schema_migrations.

The ledger makes re-runs safe and lets a deploy fail loudly when a migration was
never applied. Use --baseline once to adopt a database that predates the ledger.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

import asyncpg

API_ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = API_ROOT / "infra" / "sql"
ENV_FILES = (API_ROOT / ".env", API_ROOT.parent.parent / ".env.local")
LOCK_KEY = "chefvision-schema-migrations"
OWN_TRANSACTION = re.compile(r"^\s*(?:BEGIN|COMMIT)\s*;", re.IGNORECASE | re.MULTILINE)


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


def connection_settings(database_url: str) -> dict:
    parsed = urlparse(database_url.replace("postgresql+asyncpg", "postgresql"))
    return {
        "host": parsed.hostname,
        "port": parsed.port,
        "user": parsed.username,
        "password": unquote(parsed.password or ""),
        "database": parsed.path.lstrip("/"),
    }


async def apply_migrations(database_url: str, baseline: bool, include_seed: bool) -> int:
    files = migration_files(include_seed)
    if not files:
        print(f"No migrations found in {SQL_DIR}", file=sys.stderr)
        return 1

    connection = await asyncpg.connect(**connection_settings(database_url))
    try:
        await connection.execute("SELECT pg_advisory_lock(hashtext($1))", LOCK_KEY)
        await connection.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            "filename TEXT PRIMARY KEY, "
            "applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        applied = {
            row["filename"]
            for row in await connection.fetch("SELECT filename FROM schema_migrations")
        }

        if baseline:
            if not await connection.fetchval(
                "SELECT to_regclass('public.restaurants') IS NOT NULL"
            ):
                print(
                    "Refusing to baseline a database without the core schema "
                    "(public.restaurants is missing).",
                    file=sys.stderr,
                )
                return 1
            pending = [path.name for path in files if path.name not in applied]
            for name in pending:
                await connection.execute(
                    "INSERT INTO schema_migrations (filename) VALUES ($1)", name
                )
            print(f"Baselined {len(pending)} migration(s) as already applied.")
            return 0

        pending = [path for path in files if path.name not in applied]
        if not pending:
            print("No pending migrations.")
            return 0

        for path in pending:
            sql = path.read_text(encoding="utf-8")
            print(f"Applying {path.name}...")
            try:
                if OWN_TRANSACTION.search(sql):
                    await connection.execute(sql)
                else:
                    async with connection.transaction():
                        await connection.execute(sql)
            except Exception as error:
                print(f"Failed to apply {path.name}: {error}", file=sys.stderr)
                return 1
            await connection.execute(
                "INSERT INTO schema_migrations (filename) VALUES ($1)", path.name
            )
        print(f"Applied {len(pending)} migration(s).")
        return 0
    finally:
        try:
            await connection.execute("SELECT pg_advisory_unlock(hashtext($1))", LOCK_KEY)
        except Exception:
            pass
        await connection.close()


def migration_files(include_seed: bool) -> list[Path]:
    files = sorted(SQL_DIR.glob("*.sql"))
    seeds = [path for path in files if "seed" in path.stem.lower()]
    if include_seed:
        return [path for path in files if path not in seeds] + seeds
    return [path for path in files if path not in seeds]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", default=default_database_url())
    parser.add_argument(
        "--baseline",
        action="store_true",
        help="Record every migration as applied without running it (adopt an existing database once).",
    )
    parser.add_argument(
        "--include-seed",
        action="store_true",
        help="Also apply seed files, after all schema migrations.",
    )
    args = parser.parse_args()
    return asyncio.run(apply_migrations(args.database_url, args.baseline, args.include_seed))


if __name__ == "__main__":
    raise SystemExit(main())
