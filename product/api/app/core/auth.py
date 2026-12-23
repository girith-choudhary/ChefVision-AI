"""Bearer-token authentication and restaurant membership resolution."""

from __future__ import annotations

import hmac
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated
from uuid import uuid4

import jwt
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.requests import HTTPConnection

from app.core.config import settings
from app.core.authorization import enforce_route_policy
from app.core.context import (
    RequestContext,
    current_request_context,
    reset_current_request_headers,
    reset_current_request_context,
    set_current_request_headers,
    set_current_request_context,
)
from app.core.db import get_raw_session
from app.services.auth.security import hash_token
from app.services.onboarding.constants import REQUIRED_STEPS

_JWKS_CLIENT: jwt.PyJWKClient | None = None


def _jwks_client() -> jwt.PyJWKClient:
    global _JWKS_CLIENT
    if _JWKS_CLIENT is None:
        _JWKS_CLIENT = jwt.PyJWKClient(settings.auth_jwks_url)
    return _JWKS_CLIENT


def _decode_token(token: str) -> dict:
    if settings.auth_jwks_url:
        algorithm = jwt.get_unverified_header(token).get("alg")
        key = _jwks_client().get_signing_key_from_jwt(token).key
    elif settings.auth_jwt_secret:
        algorithm = settings.auth_jwt_algorithm
        key = settings.auth_jwt_secret
    else:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured",
        )

    if not algorithm:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    try:
        return jwt.decode(
            token,
            key,
            algorithms=[algorithm],
            audience=settings.auth_jwt_audience or None,
            issuer=settings.auth_jwt_issuer or None,
            options={"require": ["sub", "exp", "jti"]},
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def _bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer authentication is required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer authentication is required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return token


def decode_bearer_token(authorization: str | None) -> tuple[str, dict]:
    token = _bearer_token(authorization)
    return token, _decode_token(token)


def _token_user_id(claims: dict) -> int:
    try:
        return int(str(claims["sub"]))
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def _session_is_active(current_token: str | None, claims: dict) -> bool:
    if not current_token:
        return False
    return hmac.compare_digest(current_token, hash_token(str(claims["jti"])))


def _session_inactive() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Session is no longer active",
        headers={"WWW-Authenticate": "Bearer"},
    )


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    id: int
    email: str
    display_name: str


async def get_authenticated_user(
    connection: HTTPConnection,
    session: AsyncSession = Depends(get_raw_session),
    authorization: Annotated[str | None, Header()] = None,
) -> AuthenticatedUser:
    """Authenticate a user without requiring restaurant onboarding to be done."""

    token = _bearer_token(authorization)
    claims = _decode_token(token)
    user_id = _token_user_id(claims)
    await session.execute(
        text("SELECT set_config('app.user_id', :user_id, true)"),
        {"user_id": str(user_id)},
    )
    user = (
        await session.execute(
            text(
                "SELECT id, email, display_name, current_token, is_admin FROM users "
                "WHERE id = :user_id AND active = true"
            ),
            {"user_id": user_id},
        )
    ).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user is not registered in ChefVision",
        )
    if not _session_is_active(user.current_token, claims):
        raise _session_inactive()
    await session.commit()
    enforce_route_policy(
        connection,
        RequestContext(
            user_id=user.id,
            restaurant_id=0,
            roles=frozenset(),
            request_id=connection.headers.get("x-request-id") or uuid4().hex,
            is_admin=bool(user.is_admin),
        ),
    )
    return AuthenticatedUser(
        id=user.id,
        email=user.email or "",
        display_name=user.display_name,
    )


async def _ensure_onboarding_complete(
    session: AsyncSession, user_id: int, restaurant_id: int
) -> None:
    completed = set(
        (
            await session.execute(
                text(
                    "SELECT step FROM onboarding_interactions "
                    "WHERE user_id = :user_id AND restaurant_id = :restaurant_id"
                ),
                {"user_id": user_id, "restaurant_id": restaurant_id},
            )
        ).scalars()
    )
    if completed:
        if all(step in completed for step in REQUIRED_STEPS):
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Complete onboarding before accessing the platform",
        )
    restaurant_name = (
        await session.execute(
            text("SELECT name FROM restaurants WHERE id = :restaurant_id"),
            {"restaurant_id": restaurant_id},
        )
    ).scalar_one_or_none()
    if restaurant_name is not None and not (restaurant_name or "").strip():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Complete onboarding before accessing the platform",
        )


async def _resolve_context(
    connection: HTTPConnection,
    authorization: str | None,
    session: AsyncSession,
) -> RequestContext:
    token = _bearer_token(authorization)
    claims = _decode_token(token)
    user_id = _token_user_id(claims)
    await session.execute(
        text("SELECT set_config('app.user_id', :user_id, true)"),
        {"user_id": str(user_id)},
    )
    resolved = (
        await session.execute(
            text(
                "SELECT u.id AS user_id, u.current_token, u.is_admin, "
                "m.restaurant_id, m.id AS membership_id "
                "FROM users u "
                "LEFT JOIN restaurant_memberships m "
                "  ON m.user_id = u.id AND m.active = true "
                "WHERE u.id = :user_id AND u.active = true "
                "ORDER BY m.restaurant_id "
                "LIMIT 1"
            ),
            {"user_id": user_id},
        )
    ).first()
    if resolved is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user is not registered in ChefVision",
        )
    if not _session_is_active(resolved.current_token, claims):
        raise _session_inactive()
    if resolved.restaurant_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The authenticated user has no restaurant membership",
        )

    await session.execute(
        text("SELECT set_config('app.restaurant_id', :restaurant_id, true)"),
        {"restaurant_id": str(resolved.restaurant_id)},
    )
    await _ensure_onboarding_complete(
        session, resolved.user_id, resolved.restaurant_id
    )
    roles, permissions = await _load_access(session, resolved.membership_id)
    request_id = connection.headers.get("x-request-id") or uuid4().hex
    return RequestContext(
        user_id=resolved.user_id,
        restaurant_id=resolved.restaurant_id,
        roles=roles,
        request_id=request_id,
        permissions=permissions,
        is_admin=bool(resolved.is_admin),
    )


async def _load_access(
    session: AsyncSession, membership_id: int
) -> tuple[frozenset[str], frozenset[str]]:
    """Resolve role names and effective permissions for one membership.

    Effective permissions are role grants plus direct allows, minus direct
    denies. Roles are tenant-defined, so no role name is special-cased.
    """

    roles = frozenset(
        (
            await session.execute(
                text(
                    "SELECT r.name FROM roles r "
                    "JOIN membership_roles mr ON mr.role_id = r.id "
                    "WHERE mr.membership_id = :membership_id AND r.active = true"
                ),
                {"membership_id": membership_id},
            )
        ).scalars()
    )
    permissions = frozenset(
        (
            await session.execute(
                text(
                    "WITH granted AS ("
                    "  SELECT rp.permission_key "
                    "  FROM membership_roles mr "
                    "  JOIN roles r ON r.id = mr.role_id AND r.active = true "
                    "  JOIN role_permissions rp ON rp.role_id = mr.role_id "
                    "  WHERE mr.membership_id = :membership_id "
                    "  UNION "
                    "  SELECT permission_key FROM membership_permissions "
                    "  WHERE membership_id = :membership_id AND effect = 'allow'"
                    "), denied AS ("
                    "  SELECT permission_key FROM membership_permissions "
                    "  WHERE membership_id = :membership_id AND effect = 'deny'"
                    ") "
                    "SELECT permission_key FROM granted "
                    "EXCEPT SELECT permission_key FROM denied"
                ),
                {"membership_id": membership_id},
            )
        ).scalars()
    )
    return roles, permissions


async def get_request_context(
    connection: HTTPConnection,
    session: AsyncSession = Depends(get_raw_session),
    authorization: Annotated[str | None, Header()] = None,
) -> AsyncIterator[RequestContext]:
    # Nested/internal calls inherit the ContextVar from the outer request, so
    # only the outermost request decodes the token and looks up memberships.
    existing = current_request_context()
    if existing is not None:
        enforce_route_policy(connection, existing)
        connection.state.request_context = existing
        yield existing
        return

    context = await _resolve_context(connection, authorization, session)
    # End the auth transaction so its pooled connection is released while the
    # endpoint runs; route sessions apply their own tenant scope.
    await session.commit()
    enforce_route_policy(connection, context)
    token = set_current_request_context(context)
    headers = {"Authorization": authorization} if authorization else {}
    headers_token = set_current_request_headers(headers) if headers else None
    connection.state.request_context = context
    try:
        yield context
    finally:
        if headers_token is not None:
            reset_current_request_headers(headers_token)
        reset_current_request_context(token)
