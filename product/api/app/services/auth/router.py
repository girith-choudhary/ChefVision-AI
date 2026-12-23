import ipaddress
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    AuthenticatedUser,
    decode_bearer_token,
    get_authenticated_user,
    get_request_context,
)
from app.core.config import settings
from app.core.context import RequestContext
from app.core.db import get_raw_session
from app.core.route_policies import catalog_for_app
from app.services.auth.mailer import send_password_reset_email
from app.services.auth.schemas import (
    AuthResponse,
    AuthUser,
    ForgotPasswordRequest,
    LoginRequest,
    PasswordResetRequested,
    RestaurantOption,
    ResetPasswordRequest,
    SignupRequest,
    VerifyPasswordResetRequest,
)
from app.services.auth.security import (
    create_access_token,
    generate_password_reset_code,
    hash_password,
    hash_password_reset_code,
    hash_token,
    new_token_id,
    verify_password,
)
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


def _client_ip(request: Request) -> str | None:
    host = request.client.host if request.client else None
    if not host:
        return None
    try:
        return str(ipaddress.ip_address(host))
    except ValueError:
        return None


def _session_expiry() -> datetime:
    return datetime.now(UTC) + timedelta(hours=settings.auth_token_ttl_hours)


async def _activate_session(
    session: AsyncSession,
    request: Request,
    user_id: int,
    token_hash: str,
    parent_id: int | None = None,
) -> None:
    await session.execute(
        text(
            "UPDATE users SET current_token = :token_hash, "
            "updated_at = CURRENT_TIMESTAMP WHERE id = :user_id"
        ),
        {"token_hash": token_hash, "user_id": user_id},
    )
    await session.execute(
        text(
            "INSERT INTO user_sessions "
            "(user_id, event, token_hash, expires_at, parent_id, request_ip, request_id) "
            "VALUES (:user_id, 'login', :token_hash, :expires_at, :parent_id, "
            "CAST(:request_ip AS inet), :request_id)"
        ),
        {
            "user_id": user_id,
            "token_hash": token_hash,
            "expires_at": _session_expiry(),
            "parent_id": parent_id,
            "request_ip": _client_ip(request),
            "request_id": request.headers.get("x-request-id"),
        },
    )


async def _session_user(
    session: AsyncSession,
    user_id: int,
    email: str,
    display_name: str,
) -> AuthUser:
    await session.execute(
        text("SELECT set_config('app.user_id', :user_id, true)"),
        {"user_id": str(user_id)},
    )
    is_admin = bool(
        (
            await session.execute(
                text("SELECT is_admin FROM users WHERE id = :user_id"),
                {"user_id": user_id},
            )
        ).scalar_one_or_none()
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
            {"user_id": user_id},
        )
    ).first()
    if membership is None:
        return AuthUser(
            id=user_id,
            email=email,
            display_name=display_name,
            restaurant_id=None,
            restaurant_name=None,
            role=None,
            onboarding_completed=False,
            onboarding_next_step="restaurant",
            is_admin=is_admin,
        )

    state = await onboarding_service.load_state(
        session, user_id, membership.restaurant_id
    )
    return AuthUser(
        id=user_id,
        email=email,
        display_name=display_name,
        restaurant_id=membership.restaurant_id,
        restaurant_name=membership.name or None,
        role=membership.role,
        onboarding_completed=state.onboarding_completed,
        onboarding_next_step=state.next_step,
        is_admin=is_admin,
    )


async def _session_auth_response(
    session: AsyncSession,
    user_id: int,
    email: str,
    display_name: str,
    token: str,
) -> AuthResponse:
    return AuthResponse(
        access_token=token,
        user=await _session_user(session, user_id, email, display_name),
    )


@router.get("/session", response_model=AuthUser)
async def read_session(
    user: AuthenticatedUser = Depends(get_authenticated_user),
    session: AsyncSession = Depends(get_raw_session),
) -> AuthUser:
    """Verify the bearer token is the user's active session and return the user."""
    return await _session_user(session, user.id, user.email, user.display_name)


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
        jti = new_token_id()
        await _activate_session(session, request, created.user_id, hash_token(jti))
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
        create_access_token(created.user_id, email, token_id=jti),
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
    request: Request,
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

    jti = new_token_id()
    await _activate_session(session, request, user.id, hash_token(jti))
    response = await _session_auth_response(
        session,
        user.id,
        user.email or "",
        user.display_name,
        create_access_token(user.id, user.email, token_id=jti),
    )
    await session.commit()
    return response


@router.post(
    "/forgot-password",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=PasswordResetRequested,
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    session: AsyncSession = Depends(get_raw_session),
) -> PasswordResetRequested:
    """Email a one-time 10-character code that expires in 10 minutes."""
    email = payload.email.strip().lower()
    code = generate_password_reset_code()
    expires_at = datetime.now(UTC) + timedelta(
        minutes=settings.password_reset_code_ttl_minutes
    )
    row = (
        await session.execute(
            text(
                "SELECT user_id, email, display_name FROM auth_create_password_reset("
                ":email, :code_hash, :expires_at, CAST(:request_ip AS inet), :request_id)"
            ),
            {
                "email": email,
                "code_hash": hash_password_reset_code(code),
                "expires_at": expires_at,
                "request_ip": _client_ip(request),
                "request_id": request.headers.get("x-request-id"),
            },
        )
    ).first()
    await session.commit()
    if row is not None:
        link = f"{settings.frontend_url.rstrip('/')}/reset-password?code={code}"
        await send_password_reset_email(row.email or email, code, link)
    return PasswordResetRequested()


@router.post("/reset-password", response_model=AuthResponse)
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    session: AsyncSession = Depends(get_raw_session),
) -> AuthResponse:
    """Exchange a valid reset code for a new password and session token."""
    if payload.password != payload.confirm_password:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Passwords do not match")

    jti = new_token_id()
    consumed = (
        await session.execute(
            text(
                "SELECT user_id, email, display_name FROM auth_consume_password_reset("
                ":code_hash, :password_hash, :token_hash, :expires_at, "
                "CAST(:request_ip AS inet), :request_id)"
            ),
            {
                "code_hash": hash_password_reset_code(payload.code),
                "password_hash": hash_password(payload.password),
                "token_hash": hash_token(jti),
                "expires_at": _session_expiry(),
                "request_ip": _client_ip(request),
                "request_id": request.headers.get("x-request-id"),
            },
        )
    ).first()
    if consumed is None:
        await session.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired code")

    token = create_access_token(consumed.user_id, consumed.email, token_id=jti)
    response = await _session_auth_response(
        session,
        consumed.user_id,
        consumed.email or "",
        consumed.display_name,
        token,
    )
    await session.commit()
    return response


@router.post("/reset-password/verify", status_code=status.HTTP_204_NO_CONTENT)
async def verify_password_reset(
    payload: VerifyPasswordResetRequest,
    session: AsyncSession = Depends(get_raw_session),
) -> Response:
    """Authenticate a reset link code without consuming it."""
    valid = (
        await session.execute(
            text("SELECT auth_verify_password_reset(:code_hash)"),
            {"code_hash": hash_password_reset_code(payload.code)},
        )
    ).scalar_one()
    if not valid:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired code")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
    """End the current session: clear the pinned token and log the event."""
    _, claims = decode_bearer_token(authorization)
    user_id = int(str(claims["sub"]))
    await session.execute(
        text("SELECT set_config('app.user_id', :user_id, true)"),
        {"user_id": str(user_id)},
    )
    await session.execute(
        text(
            "UPDATE users SET current_token = NULL, updated_at = CURRENT_TIMESTAMP "
            "WHERE id = :user_id"
        ),
        {"user_id": user_id},
    )
    await session.execute(
        text(
            "INSERT INTO user_sessions (user_id, event, token_hash) "
            "VALUES (:user_id, 'logout', :token_hash)"
        ),
        {
            "user_id": user_id,
            "token_hash": hash_token(str(claims["jti"])),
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
