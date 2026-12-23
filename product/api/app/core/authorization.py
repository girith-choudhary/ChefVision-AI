"""Single enforcement point for route permissions.

Called from :func:`app.core.auth.get_request_context`, which every protected
router already depends on. Failing closed here means a route that forgets to
declare a policy is denied instead of being exposed.
"""

from __future__ import annotations

import logging

from fastapi import HTTPException, status
from starlette.requests import HTTPConnection

from app.core.context import RequestContext
from app.core.route_policies import ADMIN, AUTHENTICATED, PUBLIC, endpoint_policies

logger = logging.getLogger(__name__)


def enforce_route_policy(connection: HTTPConnection, context: RequestContext) -> None:
    """Deny the request unless the resolved context satisfies the route policy."""

    endpoint = connection.scope.get("endpoint")
    policy = endpoint_policies(connection.app).get(endpoint) if endpoint else None
    if policy is None:
        logger.error("Access policy lookup failed: no matched route in scope")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This endpoint has no declared access policy",
        )

    if policy in (PUBLIC, AUTHENTICATED):
        return

    if policy == ADMIN:
        if not context.is_admin:
            logger.info(
                "Access denied request_id=%s user_id=%s restaurant_id=%s permission=%s",
                context.request_id,
                context.user_id,
                context.restaurant_id,
                policy,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Administrator access is required",
            )
        return

    if not context.has_permission(policy):
        logger.info(
            "Access denied request_id=%s user_id=%s restaurant_id=%s permission=%s",
            context.request_id,
            context.user_id,
            context.restaurant_id,
            policy,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"The authenticated user does not have the '{policy}' permission",
        )
