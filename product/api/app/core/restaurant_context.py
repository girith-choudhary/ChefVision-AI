from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.services.accounting.models import Restaurant


async def get_current_restaurant_id(session: AsyncSession = Depends(get_session)) -> int:
    restaurant_ids = (
        await session.scalars(select(Restaurant.id).order_by(Restaurant.id))
    ).all()

    if not restaurant_ids:
        raise HTTPException(status_code=404, detail="No restaurant is configured for this account")
    if len(restaurant_ids) > 1:
        raise HTTPException(
            status_code=409,
            detail="Multiple restaurants are configured; operator authentication is required",
        )

    return restaurant_ids[0]
