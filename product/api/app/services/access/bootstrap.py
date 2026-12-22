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
        await session.execute(
            text("SELECT rbac_bootstrap(CAST(:keys AS text[]))"),
            {"keys": list(permission_keys)},
        )
        await session.commit()
