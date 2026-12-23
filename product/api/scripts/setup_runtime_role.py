#!/usr/bin/env python3
"""Create the restricted runtime database role and grant least-privilege access.

The application connects as this role, which has no SUPERUSER and no BYPASSRLS
attributes, so every row-level security policy is enforced. Migrations and
admin scripts connect with DATABASE_ADMIN_URL (the database owner).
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
ENV_FILES = (API_ROOT / ".env", API_ROOT.parent.parent / ".env.local")
IDENTIFIER = re.compile(r"^[a-z_][a-z0-9_]*$")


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


def default_admin_url() -> str:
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


async def setup_role(database_url: str, role: str, password: str | None) -> None:
    if not IDENTIFIER.fullmatch(role):
        raise ValueError(f"Invalid role name: {role!r}")

    connection = await asyncpg.connect(**connection_settings(database_url))
    try:
        database_name = await connection.fetchval("SELECT current_database()")
        if not await connection.fetchval(
            "SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = $1)", role
        ):
            await connection.execute(
                f"CREATE ROLE {role} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                "NOINHERIT NOREPLICATION NOBYPASSRLS"
            )
        else:
            await connection.execute(
                f"ALTER ROLE {role} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                "NOINHERIT NOREPLICATION NOBYPASSRLS"
            )

        if password:
            literal = await connection.fetchval("SELECT quote_literal($1)", password)
            await connection.execute(f"ALTER ROLE {role} PASSWORD {literal}")

        await connection.execute(
            f'GRANT CONNECT ON DATABASE "{database_name}" TO {role}'
        )
        await connection.execute(f"GRANT USAGE ON SCHEMA public TO {role}")
        await connection.execute(
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {role}"
        )
        await connection.execute(
            f"GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO {role}"
        )
        await connection.execute(
            f"GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO {role}"
        )
        if await connection.fetchval("SELECT to_regclass('public.user_sessions')"):
            await connection.execute(
                f"REVOKE UPDATE, DELETE ON user_sessions FROM {role}"
            )
        await connection.execute(
            "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {role}"
        )
        await connection.execute(
            "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
            f"GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO {role}"
        )
        await connection.execute(
            "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
            f"GRANT EXECUTE ON FUNCTIONS TO {role}"
        )
        print(f"Runtime role ready: {role}")
    finally:
        await connection.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", default=default_admin_url())
    parser.add_argument("--role", default="chefvision_app")
    parser.add_argument("--password", default=None)
    args = parser.parse_args()
    try:
        asyncio.run(setup_role(args.database_url, args.role, args.password))
    except Exception as error:
        print(f"Failed to set up runtime role: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
