"""Authentication helpers for integration tests."""

from __future__ import annotations

import asyncio
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import unquote, urlparse

import asyncpg
import jwt

from app.core.config import settings


def permission_keys() -> list[str]:
    from app.core.route_policies import catalog_for_app
    from app.main import app

    return sorted(catalog_for_app(app))

TEST_USER_EMAIL = "pytest-suite-user@example.invalid"


def database_settings() -> dict:
    parsed = urlparse(
        settings.admin_database_url.replace("postgresql+asyncpg", "postgresql")
    )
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
            "SELECT id FROM users WHERE lower(email) = lower($1)",
            TEST_USER_EMAIL,
        )
        if user_id is None:
            user_id = await connection.fetchval(
                "INSERT INTO users (email, display_name) VALUES ($1, $2) RETURNING id",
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


def mint_token(user_id: int, secret: str | None = None) -> tuple[str, str]:
    """Create a JWT and its session id (jti) without pinning it in the DB."""
    jti = secrets.token_urlsafe(24)
    token = jwt.encode(
        {
            "sub": str(user_id),
            "jti": jti,
            "exp": datetime.now(UTC) + timedelta(hours=1),
        },
        secret or settings.auth_jwt_secret,
        algorithm=settings.auth_jwt_algorithm,
    )
    return token, jti


async def activate_session(user_id: int, jti: str) -> None:
    """Pin the session id as the user's single active token."""
    connection = await asyncpg.connect(**database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        await connection.execute(
            "UPDATE users SET current_token = $1 WHERE id = $2",
            hashlib.sha256(jti.encode()).hexdigest(),
            user_id,
        )
    finally:
        await connection.close()


async def async_auth_headers(
    user_id: int, secret: str | None = None
) -> dict[str, str]:
    token, jti = mint_token(user_id, secret)
    await activate_session(user_id, jti)
    return {"Authorization": f"Bearer {token}"}


def auth_headers(user_id: int) -> dict[str, str]:
    token, jti = mint_token(user_id)
    asyncio.run(activate_session(user_id, jti))
    return {"Authorization": f"Bearer {token}"}
