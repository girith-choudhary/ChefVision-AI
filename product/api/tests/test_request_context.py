import asyncio
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import HTTPException

from app.core.auth import _bearer_token, _decode_token
from app.core.config import settings
from app.core.context import (
    RequestContext,
    current_request_context,
    require_current_request_context,
    reset_current_request_context,
    set_current_request_context,
)
from app.core.db import get_session


def _context(restaurant_id: int = 3) -> RequestContext:
    return RequestContext(
        user_id=7,
        external_user_id="test-user",
        tenant_id=restaurant_id,
        restaurant_id=restaurant_id,
        restaurant_ids=frozenset({restaurant_id}),
        roles=frozenset({"manager"}),
        request_id="request-123",
    )


def test_request_context_is_scoped_and_resettable():
    assert current_request_context() is None
    token = set_current_request_context(_context())
    try:
        assert require_current_request_context().restaurant_id == 3
    finally:
        reset_current_request_context(token)
    assert current_request_context() is None


def test_missing_context_fails_closed():
    with pytest.raises(HTTPException) as raised:
        require_current_request_context()
    assert raised.value.status_code == 401


def test_session_dependency_rejects_missing_context_before_opening_database():
    async def scenario():
        dependency = get_session()
        with pytest.raises(HTTPException) as raised:
            await anext(dependency)
        assert raised.value.status_code == 401

    asyncio.run(scenario())


def test_bearer_token_parser():
    assert _bearer_token("Bearer abc.def") == "abc.def"
    with pytest.raises(HTTPException):
        _bearer_token(None)
    with pytest.raises(HTTPException):
        _bearer_token("Basic abc")


def test_jwt_decoder_uses_configured_secret(monkeypatch):
    monkeypatch.setattr(settings, "auth_jwt_secret", "unit-test-secret")
    monkeypatch.setattr(settings, "auth_jwt_algorithm", "HS256")
    monkeypatch.setattr(settings, "auth_jwt_issuer", "chefvision-tests")
    monkeypatch.setattr(settings, "auth_jwt_audience", "chefvision-api")
    token = jwt.encode(
        {
            "sub": "test-user",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
            "iss": "chefvision-tests",
            "aud": "chefvision-api",
        },
        "unit-test-secret",
        algorithm="HS256",
    )
    assert _decode_token(token)["sub"] == "test-user"
