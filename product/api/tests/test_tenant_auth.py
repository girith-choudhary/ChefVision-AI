import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import unquote, urlparse

import asyncpg
import httpx
import jwt
from fastapi.testclient import TestClient

from app.main import app
from tests.auth_support import permission_keys


def _database_settings():
    parsed = urlparse(
        app.state.settings.admin_database_url.replace("postgresql+asyncpg", "postgresql")
    )
    return {
        "host": parsed.hostname,
        "port": parsed.port,
        "user": parsed.username,
        "password": unquote(parsed.password or ""),
        "database": parsed.path.lstrip("/"),
    }


def _token(user_id: int, secret: str) -> str:
    return jwt.encode(
        {"sub": str(user_id), "exp": datetime.now(UTC) + timedelta(minutes=5)},
        secret,
        algorithm="HS256",
    )


async def _create_tenant_fixture(email_prefix: str):
    connection = await asyncpg.connect(**_database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        restaurant_id = await connection.fetchval(
            "INSERT INTO restaurants (name) VALUES ($1) RETURNING id",
            f"Tenant Test {uuid.uuid4().hex[:8]}",
        )
        user_id = await connection.fetchval(
            "INSERT INTO users (email) VALUES ($1) RETURNING id",
            f"{email_prefix}@example.test",
        )
        membership_id = await connection.fetchval(
            "INSERT INTO restaurant_memberships (user_id, restaurant_id, role) "
            "VALUES ($1, $2, 'manager') RETURNING id",
            user_id,
            restaurant_id,
        )
        await connection.execute(
            "INSERT INTO membership_permissions "
            "(restaurant_id, membership_id, permission_key, effect, granted_by) "
            "SELECT $1, $2, permission_key, 'allow', $3 "
            "FROM unnest($4::text[]) AS permission_key",
            restaurant_id,
            membership_id,
            user_id,
            permission_keys(),
        )
        return user_id, restaurant_id
    finally:
        await connection.close()


async def _create_user_without_membership(email_prefix: str) -> int:
    connection = await asyncpg.connect(**_database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        return await connection.fetchval(
            "INSERT INTO users (email) VALUES ($1) RETURNING id",
            f"{email_prefix}@example.test",
        )
    finally:
        await connection.close()


async def _delete_user(user_id: int) -> None:
    connection = await asyncpg.connect(**_database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        await connection.execute("DELETE FROM restaurant_memberships WHERE user_id = $1", user_id)
        await connection.execute("DELETE FROM users WHERE id = $1", user_id)
    finally:
        await connection.close()


async def _delete_tenant_fixture(user_id: int, restaurant_id: int):
    await _delete_user(user_id)
    connection = await asyncpg.connect(**_database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        await connection.execute("DELETE FROM restaurants WHERE id = $1", restaurant_id)
    finally:
        await connection.close()


def test_auth_context_resolves_the_users_single_membership(monkeypatch):
    email_prefix = f"tenant-test-{uuid.uuid4().hex}"
    secret = "tenant-test-secret-that-is-at-least-32-bytes"
    monkeypatch.setattr(app.state.settings, "auth_jwt_secret", secret)
    monkeypatch.setattr(app.state.settings, "auth_jwt_algorithm", "HS256")
    monkeypatch.setattr(app.state.settings, "auth_jwt_issuer", "")
    monkeypatch.setattr(app.state.settings, "auth_jwt_audience", "")

    async def scenario():
        user_id, restaurant_id = await _create_tenant_fixture(email_prefix)
        token = _token(user_id, secret)
        try:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                headers = {"Authorization": f"Bearer {token}"}
                response = await client.get("/auth/context", headers=headers)
                assert response.status_code == 200, response.text
                payload = response.json()
                assert payload["restaurant_id"] == restaurant_id
                assert payload["user_id"] == user_id

                response = await client.get("/menu", headers=headers)
                assert response.status_code == 200, response.text
        finally:
            await _delete_tenant_fixture(user_id, restaurant_id)

    asyncio.run(scenario())


def test_auth_context_rejects_unknown_user_and_missing_membership(monkeypatch):
    secret = "tenant-test-secret-that-is-at-least-32-bytes"
    monkeypatch.setattr(app.state.settings, "auth_jwt_secret", secret)
    monkeypatch.setattr(app.state.settings, "auth_jwt_algorithm", "HS256")
    monkeypatch.setattr(app.state.settings, "auth_jwt_issuer", "")
    monkeypatch.setattr(app.state.settings, "auth_jwt_audience", "")
    bare_email_prefix = f"tenant-bare-{uuid.uuid4().hex}"

    async def scenario():
        bare_user_id = await _create_user_without_membership(bare_email_prefix)
        try:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                unknown = await client.get(
                    "/auth/context",
                    headers={"Authorization": f"Bearer {_token(999_999_999, secret)}"},
                )
                assert unknown.status_code == 401, unknown.text

                bare = await client.get(
                    "/auth/context",
                    headers={"Authorization": f"Bearer {_token(bare_user_id, secret)}"},
                )
                assert bare.status_code == 403, bare.text
        finally:
            await _delete_user(bare_user_id)

    asyncio.run(scenario())


def test_business_routes_fail_closed_without_authentication():
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.get("/menu").status_code == 401
    assert client.get("/forecasting/status").status_code == 401
