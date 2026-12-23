"""Capability catalog and per-route access policy.

Every route resolves to exactly one policy. The permission key is derived
deterministically from the route path and method, so a new endpoint cannot be
added without receiving its own capability. Explicit overrides cover routes
whose URL does not describe the capability well and the routes that are public
or only require authentication.

``tests/test_rbac.py`` walks every registered route and fails when one does
not resolve to a declared policy, which keeps the endpoint surface and the
authorization surface from drifting apart.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from functools import lru_cache

from fastapi import FastAPI
from fastapi.routing import APIRoute, APIWebSocketRoute

PUBLIC = "public"
AUTHENTICATED = "authenticated"
ADMIN = "admin"

_PARAMETER = re.compile(r"^\{.*\}$")
_METHOD_ACTIONS = {
    "GET": "read",
    "POST": "create",
    "PUT": "update",
    "PATCH": "update",
    "DELETE": "delete",
    "WS": "connect",
}
# Trailing path segments that name an operation instead of a resource.
_ACTION_SEGMENTS = frozenset(
    {
        "access",
        "acknowledgments",
        "assign",
        "assignment",
        "cancel",
        "chat",
        "classify",
        "claim",
        "close",
        "comparison",
        "confirm-closure",
        "escalate",
        "events",
        "export",
        "extract",
        "frame",
        "import",
        "infer-title",
        "live",
        "orders",
        "spec",
        "stream",
        "submit",
        "transfer",
        "trigger",
        "upload",
        "voice",
        "weeks",
    }
)

# Routes whose URL is not a good capability name, plus the unauthenticated and
# authentication-only surface. Everything else is derived.
OVERRIDES: dict[tuple[str, str], str] = {
    ("GET", "/health"): PUBLIC,
    ("POST", "/auth/login"): PUBLIC,
    ("POST", "/auth/signup"): PUBLIC,
    ("POST", "/auth/forgot-password"): PUBLIC,
    ("POST", "/auth/reset-password"): PUBLIC,
    ("POST", "/auth/reset-password/verify"): PUBLIC,
    ("GET", "/auth/restaurants/available"): PUBLIC,
    ("GET", "/auth/context"): AUTHENTICATED,
    ("GET", "/auth/session"): AUTHENTICATED,
    ("GET", "/auth/restaurants"): AUTHENTICATED,
    ("POST", "/auth/logout"): AUTHENTICATED,
    ("GET", "/onboarding"): AUTHENTICATED,
    ("POST", "/onboarding/interactions"): AUTHENTICATED,
    ("GET", "/agents"): "agents.read",
    ("POST", "/agents"): "agents.create",
    ("POST", "/agents/events"): "agents.events.trigger",
    ("PUT", "/agents/{agent_name}/spec"): "agents.spec.update",
    ("POST", "/agents/{agent_name}/trigger"): "agents.trigger",
    ("POST", "/assistant/chat"): "assistant.chat",
    ("POST", "/assistant/chat/stream"): "assistant.chat.stream",
    ("POST", "/assistant/sam3/frame"): "assistant.sam3.frame.create",
    ("POST", "/assistant/upload"): "assistant.upload",
    ("POST", "/menu/uploads"): "menu.recipes.create",
    ("POST", "/menu/{menu_id}/parse"): "menu.recipes.create",
    ("GET", "/menu/uploads"): "menu.recipes.read",
    ("GET", "/menu/uploads/{upload_id}/file"): "menu.recipes.read",
    ("GET", "/menu"): "menu.read",
    ("POST", "/data/engine/orders"): "data.engine.orders.create",
    ("GET", "/traces"): ADMIN,
    ("GET", "/data/traces"): ADMIN,
    ("GET", "/data/traces/{trace_id}"): ADMIN,
    ("POST", "/timesheet/weeks/{start_date}"): "timesheet.weeks.publish",
    ("POST", "/timesheet/shifts/{shift_id}/assignment"): "timesheet.shifts.assign",
    ("DELETE", "/timesheet/shifts/{shift_id}/assignment"): "timesheet.shifts.unassign",
    ("WS", "/assistant/voice"): "assistant.voice",
    ("WS", "/assistant/sam3/live"): "assistant.sam3.live",
}


@dataclass(frozen=True, slots=True)
class Permission:
    key: str
    domain: str
    description: str


def policy_for(method: str, path: str) -> str:
    """Return the policy guarding ``method path``.

    The result is either :data:`PUBLIC`, :data:`AUTHENTICATED`, or a permission
    key such as ``inventory.stock-items.read``.
    """

    method = method.upper()
    override = OVERRIDES.get((method, path))
    if override is not None:
        return override

    segments = [segment for segment in path.split("/") if segment]
    domain = segments[0] if segments else "app"
    literals = [segment for segment in segments[1:] if not _PARAMETER.match(segment)]
    action = _METHOD_ACTIONS.get(method, method.lower())
    if literals and literals[-1] in _ACTION_SEGMENTS:
        action = literals.pop()
    resource = ".".join(literals) or "root"
    return f"{domain}.{resource}.{action}"


_HTTP_METHODS = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE"})


def iter_app_endpoints(app: FastAPI) -> Iterator[tuple[str, str, object]]:
    """Yield ``(method, mounted path, endpoint)`` for every route.

    Included routers keep their routes un-prefixed internally, so the mount
    prefix is accumulated while walking the tree.
    """

    def walk(routes: Iterable[object], prefix: str) -> Iterator[tuple[str, str, object]]:
        for route in routes:
            included = getattr(route, "original_router", None)
            if included is not None:
                context = route.include_context
                yield from walk(included.routes, prefix + (context.prefix or ""))
            elif isinstance(route, APIRoute):
                for method in sorted(route.methods & _HTTP_METHODS):
                    yield method, prefix + route.path, route.endpoint
            elif isinstance(route, APIWebSocketRoute):
                yield "WS", prefix + route.path, route.endpoint

    yield from walk(app.routes, "")


def iter_app_routes(app: FastAPI) -> Iterator[tuple[str, str]]:
    for method, path, _ in iter_app_endpoints(app):
        yield method, path


@lru_cache(maxsize=8)
def endpoint_policies(app: FastAPI) -> dict[object, str]:
    """Map each endpoint callable to its policy for request-time enforcement."""

    return {
        endpoint: policy_for(method, path)
        for method, path, endpoint in iter_app_endpoints(app)
    }


def catalog_from_routes(routes: Iterable[tuple[str, str]]) -> dict[str, Permission]:
    """Build the permission catalog from the routes that exist."""

    catalog: dict[str, Permission] = {}
    for method, path in routes:
        policy = policy_for(method, path)
        if policy in (PUBLIC, AUTHENTICATED, ADMIN):
            continue
        domain, _, capability = policy.partition(".")
        catalog.setdefault(
            policy,
            Permission(
                key=policy,
                domain=domain,
                description=capability.replace(".", " ").replace("-", " "),
            ),
        )
    return catalog


def catalog_for_app(app: FastAPI) -> dict[str, Permission]:
    return catalog_from_routes(iter_app_routes(app))
