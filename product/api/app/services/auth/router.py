from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import decode_bearer_token, get_request_context, token_digest
from app.core.context import RequestContext
from app.core.db import get_raw_session
from app.core.route_policies import catalog_for_app
from app.services.auth.schemas import (
    AuthResponse,
    AuthUser,
    LoginRequest,
    RestaurantOption,
    SignupRequest,
)
from app.services.auth.security import create_access_token, hash_password, verify_password
from app.services.onboarding import service as onboarding_service

router = APIRouter(tags=["auth"])

_DUMMY_PASSWORD_HASH = hash_password("chefvision-invalid-password")


def _auth_response(
    token: str,
    user_id: int,
    email: str,
    display_name: str,
    restaurant_id: int | None,
    restaurant_name: str | None,
    role: str | None,
    onboarding_completed: bool,
    onboarding_next_step: str | None,
) -> AuthResponse:
    return AuthResponse(
        access_token=token,
        user=AuthUser(
            id=user_id,
            email=email,
            display_name=display_name,
            restaurant_id=restaurant_id,
            restaurant_name=restaurant_name,
            role=role,
            onboarding_completed=onboarding_completed,
            onboarding_next_step=onboarding_next_step,
        ),
    )


@router.get("/restaurants/available", response_model=list[RestaurantOption])
async def available_restaurants(
    session: AsyncSession = Depends(get_raw_session),
) -> list[RestaurantOption]:
    """Named restaurants, excluding empty signup shells."""

    rows = (
        await session.execute(
            text("SELECT id, name FROM auth_list_named_restaurants()")
        )
    ).all()
    return [RestaurantOption(id=row.id, name=row.name) for row in rows]


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def signup(
    payload: SignupRequest,
    request: Request,
    session: AsyncSession = Depends(get_raw_session),
) -> AuthResponse:
    email = payload.email.strip().lower()

    existing = await session.execute(
        text("SELECT id FROM auth_find_user(:identifier)"),
        {"identifier": email},
    )
    if existing.first() is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "An account with that email already exists"
        )

    try:
        created = (
            await session.execute(
                text(
                    "SELECT user_id, restaurant_id, membership_id FROM auth_create_account("
                    ":email, :display_name, :password_hash, CAST(:keys AS text[]))"
                ),
                {
                    "email": email,
                    "display_name": email,
                    "password_hash": hash_password(payload.password),
                    "keys": sorted(catalog_for_app(request.app)),
                },
            )
        ).one()
        await session.execute(
            text(
                "SELECT set_config('app.user_id', :user_id, true), "
                "set_config('app.restaurant_id', :restaurant_id, true)"
            ),
            {
                "user_id": str(created.user_id),
                "restaurant_id": str(created.restaurant_id),
            },
        )
        state = await onboarding_service.load_state(
            session, created.user_id, created.restaurant_id
        )
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "An account with that email already exists"
        ) from exc

    return _auth_response(
        create_access_token(created.user_id, email),
        created.user_id,
        email,
        email,
        created.restaurant_id,
        None,
        "manager",
        state.onboarding_completed,
        state.next_step,
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    session: AsyncSession = Depends(get_raw_session),
) -> AuthResponse:
    email = payload.email.strip().lower()

    user = (
        await session.execute(
            text(
                "SELECT id, email, display_name, password_hash, active "
                "FROM auth_find_user(:identifier)"
            ),
            {"identifier": email},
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
            "Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    await session.execute(
        text("SELECT set_config('app.user_id', :user_id, true)"),
        {"user_id": str(user.id)},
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
        return _auth_response(
            create_access_token(user.id, user.email),
            user.id,
            user.email or "",
            user.display_name,
            None,
            None,
            None,
            False,
            "restaurant",
        )

    state = await onboarding_service.load_state(
        session, user.id, membership.restaurant_id
    )
    return _auth_response(
        create_access_token(user.id, user.email),
        user.id,
        user.email or "",
        user.display_name,
        membership.restaurant_id,
        membership.name or None,
        membership.role,
        state.onboarding_completed,
        state.next_step,
    )


@router.get("/context")
async def read_context(
    context: RequestContext = Depends(get_request_context),
) -> dict:
    return {
        "request_id": context.request_id,
        "user_id": context.user_id,
        "restaurant_id": context.restaurant_id,
        "roles": sorted(context.roles),
        "permissions": sorted(context.permissions),
    }


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    authorization: Annotated[str | None, Header()] = None,
    session: AsyncSession = Depends(get_raw_session),
) -> Response:
    """Revoke the presented bearer token so it can no longer be used."""
    token, claims = decode_bearer_token(authorization)
    await session.execute(
        text(
            "INSERT INTO revoked_tokens (token_hash, expires_at) "
            "VALUES (:token_hash, :expires_at) "
            "ON CONFLICT (token_hash) DO NOTHING"
        ),
        {
            "token_hash": token_digest(token),
            "expires_at": datetime.fromtimestamp(int(claims["exp"]), UTC),
        },
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
