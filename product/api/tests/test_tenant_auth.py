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
    parsed = urlparse(app.state.settings.database_url.replace("postgresql+asyncpg", "postgresql"))
    return {
        "host": parsed.hostname,
        "port": parsed.port,
        "user": parsed.username,
        "password": unquote(parsed.password or ""),
        "database": parsed.path.lstrip("/"),
    }


async def _create_tenant_fixture(external_id: str):
    connection = await asyncpg.connect(**_database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        restaurant_ids = []
        for suffix in ("A", "B"):
            restaurant_ids.append(
                await connection.fetchval(
                    "INSERT INTO restaurants (name) VALUES ($1) RETURNING id",
                    f"Tenant Test {suffix} {uuid.uuid4().hex[:8]}",
                )
            )
        user_id = await connection.fetchval(
            "INSERT INTO users (external_id, email) VALUES ($1, $2) RETURNING id",
            external_id,
            f"{external_id}@example.test",
        )
        for restaurant_id in restaurant_ids:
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
        return user_id, restaurant_ids
    finally:
        await connection.close()


async def _delete_tenant_fixture(user_id: int, restaurant_ids: list[int]):
    connection = await asyncpg.connect(**_database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        await connection.execute("DELETE FROM restaurant_memberships WHERE user_id = $1", user_id)
        await connection.execute("DELETE FROM users WHERE id = $1", user_id)
        await connection.execute("DELETE FROM restaurants WHERE id = ANY($1::bigint[])", restaurant_ids)
    finally:
        await connection.close()


def test_auth_context_requires_explicit_restaurant_when_user_has_multiple(monkeypatch):
    external_id = f"tenant-test-{uuid.uuid4().hex}"
    secret = "tenant-test-secret-that-is-at-least-32-bytes"
    monkeypatch.setattr(app.state.settings, "auth_jwt_secret", secret)
    monkeypatch.setattr(app.state.settings, "auth_jwt_algorithm", "HS256")
    monkeypatch.setattr(app.state.settings, "auth_jwt_issuer", "")
    monkeypatch.setattr(app.state.settings, "auth_jwt_audience", "")
    token = jwt.encode(
        {"sub": external_id, "exp": datetime.now(UTC) + timedelta(minutes=5)},
        secret,
        algorithm="HS256",
    )

    async def scenario():
        user_id, restaurant_ids = await _create_tenant_fixture(external_id)
        try:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                headers = {"Authorization": f"Bearer {token}"}
                response = await client.get("/auth/context", headers=headers)
                assert response.status_code == 409, response.text

                response = await client.get(
                    "/auth/context",
                    headers={**headers, "X-Restaurant-ID": str(restaurant_ids[0])},
                )
                assert response.status_code == 200, response.text
                assert response.json()["restaurant_id"] == restaurant_ids[0]
                assert response.json()["user_id"] == user_id

                response = await client.get(
                    "/auth/context",
                    headers={**headers, "X-Restaurant-ID": "999999999"},
                )
                assert response.status_code == 403, response.text

                response = await client.get(
                    "/menu/status",
                    headers={**headers, "X-Restaurant-ID": str(restaurant_ids[0])},
                )
                assert response.status_code == 200, response.text
        finally:
            await _delete_tenant_fixture(user_id, restaurant_ids)

    asyncio.run(scenario())


def test_business_routes_fail_closed_without_authentication():
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.get("/menu/status").status_code == 401
    assert client.get("/forecasting/status").status_code == 401
