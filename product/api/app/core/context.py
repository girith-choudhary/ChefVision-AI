"""Request-scoped identity and tenant context.

The context is intentionally immutable and stored in a ContextVar. A process-wide
mutable value would leak between concurrent requests handled by the same worker.
"""

from __future__ import annotations

from contextvars import ContextVar, Token
from dataclasses import dataclass
from collections.abc import Iterable

from fastapi import HTTPException, status


@dataclass(frozen=True, slots=True)
class RequestContext:
    user_id: int
    external_user_id: str
    tenant_id: int
    restaurant_id: int
    restaurant_ids: frozenset[int]
    roles: frozenset[str]
    request_id: str
    permissions: frozenset[str] = frozenset()

    def has_role(self, *roles: str) -> bool:
        return bool(self.roles.intersection(roles))

    def require_role(self, *roles: str) -> None:
        if not self.has_role(*roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="The authenticated user does not have the required role",
            )

    def has_permission(self, *permissions: str) -> bool:
        return all(permission in self.permissions for permission in permissions)

    def has_any_permission(self, permissions: Iterable[str]) -> bool:
        return bool(self.permissions.intersection(permissions))

    def require_permission(self, *permissions: str) -> None:
        if not self.has_permission(*permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="The authenticated user does not have the required permission",
            )


_REQUEST_CONTEXT: ContextVar[RequestContext | None] = ContextVar(
    "chefvision_request_context", default=None
)

_REQUEST_HEADERS: ContextVar[dict[str, str] | None] = ContextVar(
    "chefvision_request_headers", default=None
)


def current_request_context() -> RequestContext | None:
    return _REQUEST_CONTEXT.get()


def require_current_request_context() -> RequestContext:
    context = current_request_context()
    if context is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication and restaurant context are required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return context


def set_current_request_context(context: RequestContext) -> Token[RequestContext | None]:
    return _REQUEST_CONTEXT.set(context)


def reset_current_request_context(token: Token[RequestContext | None]) -> None:
    _REQUEST_CONTEXT.reset(token)


def current_request_headers() -> dict[str, str] | None:
    """Auth headers captured when the request context was first resolved."""

    return _REQUEST_HEADERS.get()


def set_current_request_headers(headers: dict[str, str]) -> Token[dict[str, str] | None]:
    return _REQUEST_HEADERS.set(headers)


def reset_current_request_headers(token: Token[dict[str, str] | None]) -> None:
    _REQUEST_HEADERS.reset(token)
