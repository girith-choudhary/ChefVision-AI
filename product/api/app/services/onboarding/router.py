"""HTTP surface for onboarding interactions and derived status."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import AuthenticatedUser, get_authenticated_user
from app.core.db import get_raw_session
from app.services.onboarding import service
from app.services.onboarding.schemas import InteractionCreate, OnboardingState

router = APIRouter(tags=["onboarding"])


async def _onboarding_restaurant_id(session: AsyncSession, user_id: int) -> int:
    row = (
        await session.execute(
            text(
                "SELECT rm.restaurant_id "
                "FROM restaurant_memberships rm "
                "JOIN restaurants r ON r.id = rm.restaurant_id "
                "WHERE rm.user_id = :user_id AND rm.active = true "
                "ORDER BY (btrim(r.name) = '') DESC, rm.restaurant_id "
                "LIMIT 1"
            ),
            {"user_id": user_id},
        )
    ).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The authenticated user has no restaurant membership",
        )
    return row.restaurant_id


@router.get("", response_model=OnboardingState)
async def read_onboarding(
    user: AuthenticatedUser = Depends(get_authenticated_user),
    session: AsyncSession = Depends(get_raw_session),
) -> OnboardingState:
    restaurant_id = await _onboarding_restaurant_id(session, user.id)
    return await service.load_state(session, user.id, restaurant_id)


@router.post("/interactions", response_model=OnboardingState)
async def submit_interaction(
    payload: InteractionCreate,
    user: AuthenticatedUser = Depends(get_authenticated_user),
    session: AsyncSession = Depends(get_raw_session),
) -> OnboardingState:
    restaurant_id = await _onboarding_restaurant_id(session, user.id)
    await session.execute(
        text("SELECT set_config('app.restaurant_id', :restaurant_id, true)"),
        {"restaurant_id": str(restaurant_id)},
    )
    await service.record_interaction(
        session, user.id, restaurant_id, payload.step, payload.responses
    )
    state = await service.load_state(session, user.id, restaurant_id)
    await session.commit()
    return state
