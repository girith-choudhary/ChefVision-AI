from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_request_context
from app.core.context import RequestContext
from app.core.db import get_raw_session

router = APIRouter(tags=["auth"])


@router.get("/context")
async def read_context(
    context: RequestContext = Depends(get_request_context),
) -> dict:
    return {
        "request_id": context.request_id,
        "user_id": context.user_id,
        "tenant_id": context.tenant_id,
        "restaurant_id": context.restaurant_id,
        "restaurant_ids": sorted(context.restaurant_ids),
        "roles": sorted(context.roles),
    }


@router.get("/restaurants")
async def list_member_restaurants(
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_raw_session),
) -> list[dict]:
    rows = (
        await session.execute(
            text(
                "SELECT rm.restaurant_id, r.name, rm.role "
                "FROM restaurant_memberships rm "
                "JOIN restaurants r ON r.id = rm.restaurant_id "
                "WHERE rm.user_id = :user_id AND rm.active = true "
                "ORDER BY r.name"
            ),
            {"user_id": context.user_id},
        )
    ).mappings()
    return [dict(row) for row in rows]
