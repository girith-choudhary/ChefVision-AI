"""One-time RBAC hand-off for memberships that predate the permission checks."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import text

from app.core.db import SessionLocal


async def bootstrap_access(permission_keys: Sequence[str]) -> None:
    """Grant existing memberships the current catalog exactly once.

    Before RBAC every member could use every endpoint of their restaurant.
    The first deployment grants that same access directly so nobody is locked
    out; later permission changes are managed by the tenant from then on.
    """

    async with SessionLocal() as session:
        await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))
        completed = (
            await session.execute(
                text(
                    "SELECT 1 FROM rbac_state "
                    "WHERE id = 1 AND bootstrap_completed_at IS NOT NULL"
                )
            )
        ).first()
        if completed is not None:
            return

        if permission_keys:
            await session.execute(
                text(
                    "INSERT INTO membership_permissions "
                    "(restaurant_id, membership_id, permission_key, effect) "
                    "SELECT m.restaurant_id, m.id, permission_key, 'allow' "
                    "FROM restaurant_memberships m "
                    "CROSS JOIN unnest(CAST(:keys AS text[])) AS permission_key "
                    "WHERE m.active = true "
                    "ON CONFLICT (membership_id, permission_key) DO NOTHING"
                ),
                {"keys": list(permission_keys)},
            )
        await session.execute(
            text("UPDATE rbac_state SET bootstrap_completed_at = now() WHERE id = 1")
        )
        await session.commit()
