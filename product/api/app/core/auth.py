"""Bearer-token authentication and restaurant membership resolution."""

from __future__ import annotations

import hashlib
from collections.abc import AsyncIterator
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
            options={"require": ["sub", "exp"]},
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


def token_digest(token: str) -> str:
    """Digest stored in the revocation table; raw tokens are never persisted."""
    return hashlib.sha256(token.encode()).hexdigest()


def decode_bearer_token(authorization: str | None) -> tuple[str, dict]:
    token = _bearer_token(authorization)
    return token, _decode_token(token)


async def _ensure_token_active(session: AsyncSession, token: str) -> None:
    revoked = (
        await session.execute(
            text("SELECT 1 FROM revoked_tokens WHERE token_hash = :token_hash"),
            {"token_hash": token_digest(token)},
        )
    ).first()
    if revoked is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has been revoked",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def _resolve_context(
    connection: HTTPConnection,
    authorization: str | None,
    selected_restaurant_id: int | None,
    session: AsyncSession,
) -> RequestContext:
    token = _bearer_token(authorization)
    claims = _decode_token(token)
    await _ensure_token_active(session, token)
    external_user_id = str(claims["sub"])
    await session.execute(
        text("SELECT set_config('app.external_user_id', :external_id, true)"),
        {"external_id": external_user_id},
    )

    user = (
        await session.execute(
            text(
                "SELECT id FROM users "
                "WHERE external_id = :external_id AND active = true"
            ),
            {"external_id": external_user_id},
        )
    ).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user is not registered in ChefVision",
        )
    await session.execute(
        text("SELECT set_config('app.user_id', :user_id, true)"),
        {"user_id": str(user.id)},
    )

    memberships = (
        await session.execute(
            text(
                "SELECT id, restaurant_id, role FROM restaurant_memberships "
                "WHERE user_id = :user_id AND active = true "
                "ORDER BY restaurant_id"
            ),
            {"user_id": user.id},
        )
    ).all()
    if not memberships:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The authenticated user has no restaurant membership",
        )

    restaurant_ids = frozenset(row.restaurant_id for row in memberships)
    if selected_restaurant_id is None:
        if len(restaurant_ids) != 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="X-Restaurant-ID is required when the user belongs to multiple restaurants",
            )
        restaurant_id = next(iter(restaurant_ids))
    else:
        if selected_restaurant_id not in restaurant_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="The authenticated user is not a member of the requested restaurant",
            )
        restaurant_id = selected_restaurant_id

    await session.execute(
        text("SELECT set_config('app.restaurant_id', :restaurant_id, true)"),
        {"restaurant_id": str(restaurant_id)},
    )
    membership_id = next(
        row.id for row in memberships if row.restaurant_id == restaurant_id
    )
    roles, permissions = await _load_access(session, membership_id)
    request_id = connection.headers.get("x-request-id") or uuid4().hex
    return RequestContext(
        user_id=user.id,
        external_user_id=external_user_id,
        tenant_id=restaurant_id,
        restaurant_id=restaurant_id,
        restaurant_ids=restaurant_ids,
        roles=roles,
        request_id=request_id,
        permissions=permissions,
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
    selected_restaurant_id: Annotated[int | None, Header(alias="X-Restaurant-ID")] = None,
) -> AsyncIterator[RequestContext]:
    # Nested/internal calls inherit the ContextVar from the outer request, so
    # only the outermost request decodes the token and looks up memberships.
    existing = current_request_context()
    if existing is not None:
        if (
            selected_restaurant_id is not None
            and selected_restaurant_id not in existing.restaurant_ids
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="The authenticated user is not a member of the requested restaurant",
            )
        enforce_route_policy(connection, existing)
        connection.state.request_context = existing
        yield existing
        return

    context = await _resolve_context(
        connection, authorization, selected_restaurant_id, session
    )
    enforce_route_policy(connection, context)
    token = set_current_request_context(context)
    headers = {}
    if authorization:
        headers["Authorization"] = authorization
    if selected_restaurant_id is not None:
        headers["X-Restaurant-ID"] = str(selected_restaurant_id)
    headers_token = set_current_request_headers(headers) if headers else None
    connection.state.request_context = context
    try:
        yield context
    finally:
        if headers_token is not None:
            reset_current_request_headers(headers_token)
        reset_current_request_context(token)
