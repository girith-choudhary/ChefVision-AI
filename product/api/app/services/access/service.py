"""SQL for tenant-defined roles, permission bundles, and member assignments."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.context import RequestContext
from app.core.route_policies import Permission
from app.services.access.schemas import (
    MemberPermissionOverride,
    RoleCreate,
    RoleUpdate,
)

_ROLE_SELECT = (
    "SELECT r.id, r.name, r.description, r.active, "
    "COALESCE(array_agg(DISTINCT rp.permission_key) "
    "         FILTER (WHERE rp.permission_key IS NOT NULL), '{}') AS permissions, "
    "(SELECT count(*) FROM membership_roles mr WHERE mr.role_id = r.id) AS member_count "
    "FROM roles r "
    "LEFT JOIN role_permissions rp ON rp.role_id = r.id "
    "WHERE r.restaurant_id = :restaurant_id "
)


def _validate_permission_keys(catalog: Mapping[str, Permission], keys: Iterable[str]) -> None:
    unknown = sorted(set(keys) - set(catalog))
    if unknown:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Unknown permission(s): {', '.join(unknown)}",
        )


def _require_can_grant(context: RequestContext, keys: Iterable[str]) -> None:
    """An actor can only hand out capabilities they already hold."""

    missing = sorted(set(keys) - context.permissions)
    if missing:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Cannot grant permissions the actor does not hold: " + ", ".join(missing),
        )


async def _require_role(session: AsyncSession, restaurant_id: int, role_id: int) -> None:
    row = (
        await session.execute(
            text("SELECT 1 FROM roles WHERE id = :role_id AND restaurant_id = :restaurant_id"),
            {"role_id": role_id, "restaurant_id": restaurant_id},
        )
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")


async def _require_membership(
    session: AsyncSession, restaurant_id: int, membership_id: int
) -> None:
    row = (
        await session.execute(
            text(
                "SELECT 1 FROM restaurant_memberships "
                "WHERE id = :membership_id AND restaurant_id = :restaurant_id"
            ),
            {"membership_id": membership_id, "restaurant_id": restaurant_id},
        )
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Membership not found")


async def list_roles(session: AsyncSession, restaurant_id: int) -> list[dict]:
    rows = (
        await session.execute(
            text(_ROLE_SELECT + "GROUP BY r.id ORDER BY lower(r.name)"),
            {"restaurant_id": restaurant_id},
        )
    ).mappings()
    return [dict(row) for row in rows]


async def get_role(session: AsyncSession, restaurant_id: int, role_id: int) -> dict:
    row = (
        await session.execute(
            text(
                _ROLE_SELECT
                + "AND r.id = :role_id GROUP BY r.id"
            ),
            {"restaurant_id": restaurant_id, "role_id": role_id},
        )
    ).mappings().first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    return dict(row)


async def create_role(
    session: AsyncSession,
    context: RequestContext,
    catalog: Mapping[str, Permission],
    payload: RoleCreate,
) -> dict:
    keys = sorted(set(payload.permission_keys))
    _validate_permission_keys(catalog, keys)
    _require_can_grant(context, keys)
    role_id = (
        await session.execute(
            text(
                "INSERT INTO roles (restaurant_id, name, description, created_by) "
                "VALUES (:restaurant_id, :name, :description, :created_by) RETURNING id"
            ),
            {
                "restaurant_id": context.restaurant_id,
                "name": payload.name,
                "description": payload.description,
                "created_by": context.user_id,
            },
        )
    ).scalar_one()
    for key in keys:
        await session.execute(
            text(
                "INSERT INTO role_permissions "
                "(restaurant_id, role_id, permission_key, granted_by) "
                "VALUES (:restaurant_id, :role_id, :permission_key, :granted_by)"
            ),
            {
                "restaurant_id": context.restaurant_id,
                "role_id": role_id,
                "permission_key": key,
                "granted_by": context.user_id,
            },
        )
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "A role with that name already exists"
        ) from exc
    return await get_role(session, context.restaurant_id, role_id)


async def update_role(
    session: AsyncSession,
    context: RequestContext,
    role_id: int,
    payload: RoleUpdate,
) -> dict:
    row = (
        await session.execute(
            text(
                "UPDATE roles SET "
                "name = COALESCE(:name, name), "
                "description = COALESCE(:description, description), "
                "active = COALESCE(:active, active), "
                "updated_at = now() "
                "WHERE id = :role_id AND restaurant_id = :restaurant_id RETURNING id"
            ),
            {
                "name": payload.name,
                "description": payload.description,
                "active": payload.active,
                "role_id": role_id,
                "restaurant_id": context.restaurant_id,
            },
        )
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "A role with that name already exists"
        ) from exc
    return await get_role(session, context.restaurant_id, role_id)


async def delete_role(session: AsyncSession, context: RequestContext, role_id: int) -> None:
    row = (
        await session.execute(
            text(
                "DELETE FROM roles WHERE id = :role_id AND restaurant_id = :restaurant_id "
                "RETURNING id"
            ),
            {"role_id": role_id, "restaurant_id": context.restaurant_id},
        )
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    await session.commit()


async def replace_role_permissions(
    session: AsyncSession,
    context: RequestContext,
    catalog: Mapping[str, Permission],
    role_id: int,
    permission_keys: list[str],
) -> dict:
    keys = sorted(set(permission_keys))
    _validate_permission_keys(catalog, keys)
    _require_can_grant(context, keys)
    await _require_role(session, context.restaurant_id, role_id)
    await session.execute(
        text(
            "DELETE FROM role_permissions "
            "WHERE role_id = :role_id AND restaurant_id = :restaurant_id"
        ),
        {"role_id": role_id, "restaurant_id": context.restaurant_id},
    )
    for key in keys:
        await session.execute(
            text(
                "INSERT INTO role_permissions "
                "(restaurant_id, role_id, permission_key, granted_by) "
                "VALUES (:restaurant_id, :role_id, :permission_key, :granted_by)"
            ),
            {
                "restaurant_id": context.restaurant_id,
                "role_id": role_id,
                "permission_key": key,
                "granted_by": context.user_id,
            },
        )
    await session.commit()
    return await get_role(session, context.restaurant_id, role_id)


async def list_members(session: AsyncSession, restaurant_id: int) -> list[dict]:
    rows = (
        await session.execute(
            text(
                "SELECT m.id AS membership_id, m.user_id, u.external_id AS username, "
                "u.display_name, m.active, "
                "COALESCE(array_agg(DISTINCT r.id) FILTER (WHERE r.id IS NOT NULL), '{}') "
                "  AS role_ids, "
                "COALESCE(array_agg(DISTINCT r.name) FILTER (WHERE r.name IS NOT NULL), '{}') "
                "  AS role_names "
                "FROM restaurant_memberships m "
                "JOIN users u ON u.id = m.user_id "
                "LEFT JOIN membership_roles mr ON mr.membership_id = m.id "
                "LEFT JOIN roles r ON r.id = mr.role_id "
                "WHERE m.restaurant_id = :restaurant_id "
                "GROUP BY m.id, m.user_id, u.external_id, u.display_name, m.active "
                "ORDER BY u.display_name, m.id"
            ),
            {"restaurant_id": restaurant_id},
        )
    ).mappings().all()

    overrides: dict[int, dict[str, str]] = {}
    for row in (
        await session.execute(
            text(
                "SELECT membership_id, permission_key, effect "
                "FROM membership_permissions WHERE restaurant_id = :restaurant_id"
            ),
            {"restaurant_id": restaurant_id},
        )
    ).mappings():
        overrides.setdefault(row["membership_id"], {})[row["permission_key"]] = row["effect"]

    return [
        {**dict(row), "overrides": overrides.get(row["membership_id"], {})}
        for row in rows
    ]


async def replace_member_roles(
    session: AsyncSession,
    context: RequestContext,
    membership_id: int,
    role_ids: list[int],
) -> dict:
    await _require_membership(session, context.restaurant_id, membership_id)
    unique_ids = sorted(set(role_ids))
    held: set[str] = set()
    if unique_ids:
        rows = (
            await session.execute(
                text(
                    "SELECT r.id, rp.permission_key FROM roles r "
                    "LEFT JOIN role_permissions rp ON rp.role_id = r.id "
                    "WHERE r.restaurant_id = :restaurant_id "
                    "AND r.id = ANY(CAST(:role_ids AS bigint[]))"
                ),
                {"restaurant_id": context.restaurant_id, "role_ids": unique_ids},
            )
        ).all()
        if {row.id for row in rows} != set(unique_ids):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
        held = {row.permission_key for row in rows if row.permission_key}
    _require_can_grant(context, held)

    await session.execute(
        text(
            "DELETE FROM membership_roles "
            "WHERE membership_id = :membership_id AND restaurant_id = :restaurant_id"
        ),
        {"membership_id": membership_id, "restaurant_id": context.restaurant_id},
    )
    for role_id in unique_ids:
        await session.execute(
            text(
                "INSERT INTO membership_roles "
                "(restaurant_id, membership_id, role_id, assigned_by) "
                "VALUES (:restaurant_id, :membership_id, :role_id, :assigned_by)"
            ),
            {
                "restaurant_id": context.restaurant_id,
                "membership_id": membership_id,
                "role_id": role_id,
                "assigned_by": context.user_id,
            },
        )
    await session.commit()
    members = await list_members(session, context.restaurant_id)
    return next(member for member in members if member["membership_id"] == membership_id)


async def replace_member_permissions(
    session: AsyncSession,
    context: RequestContext,
    catalog: Mapping[str, Permission],
    membership_id: int,
    overrides: list[MemberPermissionOverride],
) -> dict:
    await _require_membership(session, context.restaurant_id, membership_id)
    deduped = {override.permission_key: override.effect for override in overrides}
    _validate_permission_keys(catalog, deduped)
    _require_can_grant(
        context, [key for key, effect in deduped.items() if effect == "allow"]
    )

    await session.execute(
        text(
            "DELETE FROM membership_permissions "
            "WHERE membership_id = :membership_id AND restaurant_id = :restaurant_id"
        ),
        {"membership_id": membership_id, "restaurant_id": context.restaurant_id},
    )
    for key, effect in sorted(deduped.items()):
        await session.execute(
            text(
                "INSERT INTO membership_permissions "
                "(restaurant_id, membership_id, permission_key, effect, granted_by) "
                "VALUES (:restaurant_id, :membership_id, :permission_key, :effect, :granted_by)"
            ),
            {
                "restaurant_id": context.restaurant_id,
                "membership_id": membership_id,
                "permission_key": key,
                "effect": effect,
                "granted_by": context.user_id,
            },
        )
    await session.commit()
    members = await list_members(session, context.restaurant_id)
    return next(member for member in members if member["membership_id"] == membership_id)
