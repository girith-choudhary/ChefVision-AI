"""Access-policy coverage and tenant RBAC behavior."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import asyncpg
import httpx
import jwt
import pytest

from app.core.route_policies import (
    AUTHENTICATED,
    PUBLIC,
    catalog_from_routes,
    iter_app_routes,
    policy_for,
)
from app.main import app
from tests.auth_support import database_settings


def _routes() -> list[tuple[str, str]]:
    return list(iter_app_routes(app))


def test_every_registered_route_resolves_to_a_policy():
    routes = _routes()
    assert len(routes) > 200
    for method, path in routes:
        assert policy_for(method, path), f"{method} {path} has no policy"


def test_every_permission_route_is_in_the_catalog():
    catalog = catalog_from_routes(_routes())
    for method, path in _routes():
        policy = policy_for(method, path)
        if policy not in (PUBLIC, AUTHENTICATED):
            assert policy in catalog, f"{method} {path} -> unknown {policy}"


def test_public_and_authenticated_routes_are_explicit():
    assert policy_for("GET", "/health") == PUBLIC
    assert policy_for("POST", "/auth/login") == PUBLIC
    assert policy_for("POST", "/auth/signup") == PUBLIC
    assert policy_for("GET", "/auth/context") == AUTHENTICATED
    assert policy_for("POST", "/auth/logout") == AUTHENTICATED
    assert policy_for("GET", "/menu/status") == "menu.status.read"


async def _create_member(external_id: str) -> tuple[int, int, int]:
    connection = await asyncpg.connect(**database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        restaurant_id = await connection.fetchval(
            "INSERT INTO restaurants (name) VALUES ($1) RETURNING id",
            f"RBAC Test {uuid.uuid4().hex[:8]}",
        )
        user_id = await connection.fetchval(
            "INSERT INTO users (external_id, email) VALUES ($1, $2) RETURNING id",
            external_id,
            f"{external_id}@example.test",
        )
        membership_id = await connection.fetchval(
            "INSERT INTO restaurant_memberships (user_id, restaurant_id, role) "
            "VALUES ($1, $2, 'member') RETURNING id",
            user_id,
            restaurant_id,
        )
        return user_id, restaurant_id, membership_id
    finally:
        await connection.close()


async def _delete_member(user_id: int, restaurant_id: int) -> None:
    connection = await asyncpg.connect(**database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        await connection.execute("DELETE FROM users WHERE id = $1", user_id)
        await connection.execute("DELETE FROM restaurants WHERE id = $1", restaurant_id)
    finally:
        await connection.close()


async def _grant(
    membership_id: int,
    restaurant_id: int,
    user_id: int,
    key: str,
    effect: str = "allow",
) -> None:
    connection = await asyncpg.connect(**database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        await connection.execute(
            "INSERT INTO membership_permissions "
            "(restaurant_id, membership_id, permission_key, effect, granted_by) "
            "VALUES ($1, $2, $3, $4, $5) "
            "ON CONFLICT (membership_id, permission_key) DO UPDATE SET effect = EXCLUDED.effect",
            restaurant_id,
            membership_id,
            key,
            effect,
            user_id,
        )
    finally:
        await connection.close()


async def _create_role(restaurant_id: int, name: str, key: str) -> int:
    connection = await asyncpg.connect(**database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        role_id = await connection.fetchval(
            "INSERT INTO roles (restaurant_id, name) VALUES ($1, $2) RETURNING id",
            restaurant_id,
            name,
        )
        await connection.execute(
            "INSERT INTO role_permissions (restaurant_id, role_id, permission_key) "
            "VALUES ($1, $2, $3)",
            restaurant_id,
            role_id,
            key,
        )
        return role_id
    finally:
        await connection.close()


def _headers(external_id: str, restaurant_id: int, secret: str) -> dict[str, str]:
    token = jwt.encode(
        {"sub": external_id, "exp": datetime.now(UTC) + timedelta(minutes=5)},
        secret,
        algorithm="HS256",
    )
    return {
        "Authorization": f"Bearer {token}",
        "X-Restaurant-ID": str(restaurant_id),
    }


def test_member_access_is_least_privilege_and_roles_compose(monkeypatch):
    external_id = f"rbac-test-{uuid.uuid4().hex}"
    secret = "rbac-test-secret-that-is-at-least-32-bytes"
    monkeypatch.setattr(app.state.settings, "auth_jwt_secret", secret)
    monkeypatch.setattr(app.state.settings, "auth_jwt_algorithm", "HS256")
    monkeypatch.setattr(app.state.settings, "auth_jwt_issuer", "")
    monkeypatch.setattr(app.state.settings, "auth_jwt_audience", "")

    async def scenario():
        user_id, restaurant_id, membership_id = await _create_member(external_id)
        try:
            headers = _headers(external_id, restaurant_id, secret)
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                # No role and no grant: default deny.
                assert (await client.get("/menu/status", headers=headers)).status_code == 403

                role_id = await _create_role(restaurant_id, "Line Cook", "menu.status.read")
                connection = await asyncpg.connect(**database_settings())
                try:
                    await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
                    await connection.execute(
                        "INSERT INTO membership_roles "
                        "(restaurant_id, membership_id, role_id, assigned_by) "
                        "VALUES ($1, $2, $3, $4)",
                        restaurant_id,
                        membership_id,
                        role_id,
                        user_id,
                    )
                finally:
                    await connection.close()

                assert (await client.get("/menu/status", headers=headers)).status_code == 200
                context = (await client.get("/auth/context", headers=headers)).json()
                assert context["roles"] == ["Line Cook"]
                assert "menu.status.read" in context["permissions"]

                # A direct deny overrides the role grant.
                await _grant(membership_id, restaurant_id, user_id, "menu.status.read", "deny")
                assert (await client.get("/menu/status", headers=headers)).status_code == 403
                context = (await client.get("/auth/context", headers=headers)).json()
                assert "menu.status.read" not in context["permissions"]
        finally:
            await _delete_member(user_id, restaurant_id)

    asyncio.run(scenario())


def test_role_cannot_be_assigned_across_restaurants():
    async def scenario():
        suffix = uuid.uuid4().hex
        first_user, first_restaurant, first_membership = await _create_member(f"rbac-a-{suffix}")
        second_user, second_restaurant, _ = await _create_member(f"rbac-b-{suffix}")
        try:
            role_id = await _create_role(second_restaurant, "Other Tenant Role", "menu.status.read")
            connection = await asyncpg.connect(**database_settings())
            try:
                await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
                with pytest.raises(asyncpg.ForeignKeyViolationError):
                    await connection.execute(
                        "INSERT INTO membership_roles (restaurant_id, membership_id, role_id) "
                        "VALUES ($1, $2, $3)",
                        first_restaurant,
                        first_membership,
                        role_id,
                    )
            finally:
                await connection.close()
        finally:
            await _delete_member(first_user, first_restaurant)
            await _delete_member(second_user, second_restaurant)

    asyncio.run(scenario())
