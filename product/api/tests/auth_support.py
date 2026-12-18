"""Authentication helpers for integration tests."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from urllib.parse import unquote, urlparse

import asyncpg
import jwt

from app.core.config import settings


def permission_keys() -> list[str]:
    from app.core.route_policies import catalog_for_app
    from app.main import app

    return sorted(catalog_for_app(app))

TEST_EXTERNAL_USER_ID = "pytest-suite-user"
TEST_USER_EMAIL = "pytest-suite-user@example.invalid"


def database_settings() -> dict:
    parsed = urlparse(settings.database_url.replace("postgresql+asyncpg", "postgresql"))
    return {
        "host": parsed.hostname,
        "port": parsed.port,
        "user": parsed.username,
        "password": unquote(parsed.password or ""),
        "database": parsed.path.lstrip("/"),
    }


async def _ensure_identity(restaurant_id: int) -> int:
    connection = await asyncpg.connect(**database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        user_id = await connection.fetchval(
            "INSERT INTO users (external_id, email, display_name) "
            "VALUES ($1, $2, $3) "
            "ON CONFLICT (external_id) DO UPDATE "
            "SET email = EXCLUDED.email, display_name = EXCLUDED.display_name "
            "RETURNING id",
            TEST_EXTERNAL_USER_ID,
            TEST_USER_EMAIL,
            "Pytest tenant user",
        )
        await connection.execute(
            "INSERT INTO restaurant_memberships (user_id, restaurant_id, role) "
            "VALUES ($1, $2, 'manager') "
            "ON CONFLICT (user_id, restaurant_id) DO NOTHING",
            user_id,
            restaurant_id,
        )
        membership_id = await connection.fetchval(
            "SELECT id FROM restaurant_memberships WHERE user_id = $1 AND restaurant_id = $2",
            user_id,
            restaurant_id,
        )
        await connection.execute(
            "INSERT INTO membership_permissions "
            "(restaurant_id, membership_id, permission_key, effect, granted_by) "
            "SELECT $1, $2, permission_key, 'allow', $3 "
            "FROM unnest($4::text[]) AS permission_key "
            "ON CONFLICT (membership_id, permission_key) DO NOTHING",
            restaurant_id,
            membership_id,
            user_id,
            permission_keys(),
        )
        return user_id
    finally:
        await connection.close()


def ensure_test_identity(restaurant_id: int) -> int:
    return asyncio.run(_ensure_identity(restaurant_id))


def auth_headers(restaurant_id: int) -> dict[str, str]:
    token = jwt.encode(
        {
            "sub": TEST_EXTERNAL_USER_ID,
            "email": TEST_USER_EMAIL,
            "exp": datetime.now(UTC) + timedelta(hours=1),
        },
        settings.auth_jwt_secret,
        algorithm=settings.auth_jwt_algorithm,
    )
    return {
        "Authorization": f"Bearer {token}",
        "X-Restaurant-ID": str(restaurant_id),
    }
