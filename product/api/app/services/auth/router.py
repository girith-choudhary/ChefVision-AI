from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_request_context
from app.core.context import RequestContext
from app.core.db import get_raw_session
from app.services.auth.schemas import (
    AuthResponse,
    AuthUser,
    LoginRequest,
    RestaurantOption,
    SignupRequest,
)
from app.services.auth.security import create_access_token, hash_password, verify_password

router = APIRouter(tags=["auth"])

_DUMMY_PASSWORD_HASH = hash_password("chefvision-invalid-password")


def _auth_response(
    token: str,
    user_id: int,
    username: str,
    display_name: str,
    restaurant_id: int,
    restaurant_name: str | None,
    role: str,
) -> AuthResponse:
    return AuthResponse(
        access_token=token,
        user=AuthUser(
            id=user_id,
            username=username,
            display_name=display_name,
            restaurant_id=restaurant_id,
            restaurant_name=restaurant_name,
            role=role,
        ),
    )


@router.get("/restaurants/available", response_model=list[RestaurantOption])
async def available_restaurants(
    session: AsyncSession = Depends(get_raw_session),
) -> list[RestaurantOption]:
    """Restaurants a new user can join, listed before anyone is signed in."""

    await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))
    rows = (
        await session.execute(text("SELECT id, name FROM restaurants ORDER BY name"))
    ).all()
    return [RestaurantOption(id=row.id, name=row.name) for row in rows]


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def signup(
    payload: SignupRequest,
    session: AsyncSession = Depends(get_raw_session),
) -> AuthResponse:
    await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))

    existing = await session.execute(
        text("SELECT 1 FROM users WHERE external_id = :username"),
        {"username": payload.username},
    )
    if existing.first() is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "That username is already taken")

    if payload.restaurant_id is None:
        restaurant = (
            await session.execute(text("SELECT id, name FROM restaurants ORDER BY id LIMIT 1"))
        ).first()
    else:
        restaurant = (
            await session.execute(
                text("SELECT id, name FROM restaurants WHERE id = :restaurant_id"),
                {"restaurant_id": payload.restaurant_id},
            )
        ).first()
    if restaurant is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Select an existing restaurant")

    user = (
        await session.execute(
            text(
                "INSERT INTO users (external_id, display_name, password_hash) "
                "VALUES (:username, :display_name, :password_hash) RETURNING id"
            ),
            {
                "username": payload.username,
                "display_name": payload.username,
                "password_hash": hash_password(payload.password),
            },
        )
    ).first()
    await session.execute(
        text(
            "INSERT INTO restaurant_memberships (user_id, restaurant_id, role) "
            "VALUES (:user_id, :restaurant_id, 'manager')"
        ),
        {"user_id": user.id, "restaurant_id": restaurant.id},
    )
    await session.commit()

    return _auth_response(
        create_access_token(payload.username),
        user.id,
        payload.username,
        payload.username,
        restaurant.id,
        restaurant.name,
        "manager",
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    session: AsyncSession = Depends(get_raw_session),
) -> AuthResponse:
    await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))

    user = (
        await session.execute(
            text(
                "SELECT id, external_id, display_name, password_hash, active "
                "FROM users WHERE external_id = :username"
            ),
            {"username": payload.username},
        )
    ).first()

    if (
        user is None
        or not user.active
        or not verify_password(payload.password, user.password_hash)
    ):
        if user is None:
            verify_password(payload.password, _DUMMY_PASSWORD_HASH)
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    membership = (
        await session.execute(
            text(
                "SELECT rm.restaurant_id, rm.role, r.name "
                "FROM restaurant_memberships rm "
                "JOIN restaurants r ON r.id = rm.restaurant_id "
                "WHERE rm.user_id = :user_id AND rm.active = true "
                "ORDER BY rm.restaurant_id LIMIT 1"
            ),
            {"user_id": user.id},
        )
    ).first()
    if membership is None:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "The authenticated user has no restaurant membership",
        )

    return _auth_response(
        create_access_token(user.external_id),
        user.id,
        user.external_id,
        user.display_name,
        membership.restaurant_id,
        membership.name,
        membership.role,
    )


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
