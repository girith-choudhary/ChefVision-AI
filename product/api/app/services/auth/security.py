"""Password hashing and access-token issuance for first-party login."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import HTTPException, status

from app.core.config import settings

_PASSWORD_ALGORITHM = "pbkdf2_sha256"
_PASSWORD_ITERATIONS = 210_000
_SALT_BYTES = 16
_RESET_CODE_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
_RESET_CODE_LENGTH = 10


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _PASSWORD_ITERATIONS)
    return "$".join(
        [
            _PASSWORD_ALGORITHM,
            str(_PASSWORD_ITERATIONS),
            base64.b64encode(salt).decode(),
            base64.b64encode(digest).decode(),
        ]
    )


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        algorithm, iterations, salt, digest = stored.split("$")
    except ValueError:
        return False
    if algorithm != _PASSWORD_ALGORITHM:
        return False
    expected = base64.b64decode(digest)
    actual = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), base64.b64decode(salt), int(iterations)
    )
    return hmac.compare_digest(actual, expected)


def new_token_id() -> str:
    """Opaque session id carried in the JWT `jti` claim."""
    return secrets.token_urlsafe(24)


def hash_token(token_id: str) -> str:
    """Value stored in users.current_token / user_sessions.token_hash."""
    return hashlib.sha256(token_id.encode()).hexdigest()


def generate_password_reset_code() -> str:
    return "".join(
        secrets.choice(_RESET_CODE_ALPHABET) for _ in range(_RESET_CODE_LENGTH)
    )


def hash_password_reset_code(code: str) -> str:
    secret = settings.password_reset_secret or settings.auth_jwt_secret
    return hmac.new(
        secret.encode(), code.strip().upper().encode(), hashlib.sha256
    ).hexdigest()


def create_access_token(
    user_id: int, email: str | None = None, token_id: str | None = None
) -> str:
    if not settings.auth_jwt_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured",
        )

    now = datetime.now(UTC)
    claims: dict[str, object] = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(hours=settings.auth_token_ttl_hours),
        "jti": token_id or new_token_id(),
    }
    if email:
        claims["email"] = email
    if settings.auth_jwt_issuer:
        claims["iss"] = settings.auth_jwt_issuer
    if settings.auth_jwt_audience:
        claims["aud"] = settings.auth_jwt_audience

    return jwt.encode(claims, settings.auth_jwt_secret, algorithm=settings.auth_jwt_algorithm)
