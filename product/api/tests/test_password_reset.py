import asyncio
import hashlib
import re
import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse

import asyncpg
import httpx
import jwt
import pytest

from app.core.config import settings
from app.main import app
from tests.auth_support import database_settings


def _connection_settings(url: str) -> dict:
    parsed = urlparse(url.replace("postgresql+asyncpg", "postgresql"))
    return {
        "host": parsed.hostname,
        "port": parsed.port,
        "user": parsed.username,
        "password": parsed.password,
        "database": parsed.path.lstrip("/"),
    }


def test_password_reset_flow(monkeypatch):
    secret = "password-reset-test-secret-at-least-32-bytes"
    monkeypatch.setattr(settings, "auth_jwt_secret", secret)
    monkeypatch.setattr(settings, "auth_jwt_algorithm", "HS256")
    monkeypatch.setattr(settings, "auth_jwt_issuer", "")
    monkeypatch.setattr(settings, "auth_jwt_audience", "")
    monkeypatch.setattr(settings, "frontend_url", "http://frontend.test")

    sent: list[dict[str, str]] = []

    async def capture_email(to_email: str, code: str, link: str) -> None:
        sent.append({"to": to_email, "code": code, "link": link})

    monkeypatch.setattr(
        "app.services.auth.router.send_password_reset_email", capture_email
    )

    email = f"reset-{uuid.uuid4().hex}@example.test"
    password = "original-password"
    new_password = "replacement-password"

    async def scenario():
        connection = await asyncpg.connect(**database_settings())
        user_id = None
        restaurant_id = None
        try:
            await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                signup = await client.post(
                    "/auth/signup", json={"email": email, "password": password}
                )
                assert signup.status_code == 201, signup.text
                signup_token = signup.json()["access_token"]
                restaurant_id = signup.json()["user"]["restaurant_id"]
                user_id = await connection.fetchval(
                    "SELECT id FROM users WHERE lower(email) = $1", email
                )

                unknown = await client.post(
                    "/auth/forgot-password",
                    json={"email": f"missing-{uuid.uuid4().hex}@example.test"},
                )
                assert unknown.status_code == 202, unknown.text
                assert sent == []

                requested = await client.post(
                    "/auth/forgot-password", json={"email": email.upper()}
                )
                assert requested.status_code == 202, requested.text
                assert len(sent) == 1
                code = sent[0]["code"]
                assert re.fullmatch(r"[A-Z0-9]{10}", code)
                assert sent[0]["to"] == email
                assert sent[0]["link"] == (
                    f"http://frontend.test/reset-password?code={code}"
                )

                stored_code_hash = await connection.fetchval(
                    "SELECT token_hash FROM user_sessions "
                    "WHERE user_id = $1 AND event = 'password_reset' "
                    "ORDER BY id DESC LIMIT 1",
                    user_id,
                )
                assert stored_code_hash != code
                assert len(stored_code_hash) == 64

                wrong_code = await client.post(
                    "/auth/reset-password",
                    json={
                        "code": "ZZZZZZZZZZ" if code != "ZZZZZZZZZZ" else "YYYYYYYYYY",
                        "password": new_password,
                        "confirm_password": new_password,
                    },
                )
                assert wrong_code.status_code == 400

                mismatch = await client.post(
                    "/auth/reset-password",
                    json={
                        "code": code,
                        "password": new_password,
                        "confirm_password": new_password + "-x",
                    },
                )
                assert mismatch.status_code == 400

                reset = await client.post(
                    "/auth/reset-password",
                    json={
                        "code": code,
                        "password": new_password,
                        "confirm_password": new_password,
                    },
                )
                assert reset.status_code == 200, reset.text
                assert reset.json()["user"]["email"] == email
                reset_token = reset.json()["access_token"]

                assert (await client.get(
                    "/auth/context", headers={"Authorization": f"Bearer {signup_token}"}
                )).status_code == 401

                old_login = await client.post(
                    "/auth/login", json={"email": email, "password": password}
                )
                assert old_login.status_code == 401

                reused = await client.post(
                    "/auth/reset-password",
                    json={
                        "code": code,
                        "password": "another-password",
                        "confirm_password": "another-password",
                    },
                )
                assert reused.status_code == 400

                reset_event = await connection.fetchrow(
                    "SELECT id, token_hash, expires_at, parent_id FROM user_sessions "
                    "WHERE user_id = $1 AND event = 'password_reset' "
                    "ORDER BY id DESC LIMIT 1",
                    user_id,
                )
                post_reset_login = await connection.fetchrow(
                    "SELECT id, parent_id, token_hash, expires_at FROM user_sessions "
                    "WHERE user_id = $1 AND event = 'login' AND parent_id = $2",
                    user_id,
                    reset_event["id"],
                )
                assert post_reset_login is not None
                assert post_reset_login["parent_id"] == reset_event["id"]

                reset_claims = jwt.decode(
                    reset_token, secret, algorithms=["HS256"], options={"verify_aud": False}
                )
                current_token = await connection.fetchval(
                    "SELECT current_token FROM users WHERE id = $1", user_id
                )
                assert current_token == hashlib.sha256(
                    reset_claims["jti"].encode()
                ).hexdigest()
                assert current_token != reset_claims["jti"]

                login = await client.post(
                    "/auth/login", json={"email": email, "password": new_password}
                )
                assert login.status_code == 200, login.text
                login_token = login.json()["access_token"]

                superseded = await client.get(
                    "/auth/context",
                    headers={"Authorization": f"Bearer {reset_token}"},
                )
                assert superseded.status_code == 401

                authenticated = await client.get(
                    "/auth/context",
                    headers={"Authorization": f"Bearer {login_token}"},
                )
                assert authenticated.status_code == 200, authenticated.text

                expired_code_request = await client.post(
                    "/auth/forgot-password", json={"email": email}
                )
                assert expired_code_request.status_code == 202
                expired_code = sent[-1]["code"]
                await connection.execute(
                    "UPDATE user_sessions SET expires_at = $1 "
                    "WHERE id = ("
                    "  SELECT id FROM user_sessions WHERE user_id = $2 "
                    "  AND event = 'password_reset' ORDER BY id DESC LIMIT 1"
                    ")",
                    datetime.now(UTC) - timedelta(minutes=1),
                    user_id,
                )
                expired = await client.post(
                    "/auth/reset-password",
                    json={
                        "code": expired_code,
                        "password": "expired-attempt",
                        "confirm_password": "expired-attempt",
                    },
                )
                assert expired.status_code == 400

                first_request = await client.post(
                    "/auth/forgot-password", json={"email": email}
                )
                assert first_request.status_code == 202
                first_code = sent[-1]["code"]
                second_request = await client.post(
                    "/auth/forgot-password", json={"email": email}
                )
                assert second_request.status_code == 202
                second_code = sent[-1]["code"]

                stale = await client.post(
                    "/auth/reset-password",
                    json={
                        "code": first_code,
                        "password": "stale-attempt",
                        "confirm_password": "stale-attempt",
                    },
                )
                assert stale.status_code == 400

                final_reset = await client.post(
                    "/auth/reset-password",
                    json={
                        "code": second_code,
                        "password": "final-password",
                        "confirm_password": "final-password",
                    },
                )
                assert final_reset.status_code == 200, final_reset.text
                final_token = final_reset.json()["access_token"]

                logout = await client.post(
                    "/auth/logout",
                    headers={"Authorization": f"Bearer {final_token}"},
                )
                assert logout.status_code == 204

                after_logout = await client.get(
                    "/auth/context",
                    headers={"Authorization": f"Bearer {final_token}"},
                )
                assert after_logout.status_code == 401
                assert (
                    await connection.fetchval(
                        "SELECT current_token FROM users WHERE id = $1", user_id
                    )
                    is None
                )
                logout_event = await connection.fetchrow(
                    "SELECT token_hash FROM user_sessions "
                    "WHERE user_id = $1 AND event = 'logout' "
                    "ORDER BY id DESC LIMIT 1",
                    user_id,
                )
                assert logout_event is not None

                await connection.execute(
                    "DELETE FROM audit_log WHERE user_id = $1", user_id
                )
                await connection.execute(
                    "DELETE FROM audit_log WHERE restaurant_id = $1", restaurant_id
                )
                await connection.execute(
                    "DELETE FROM onboarding_interactions WHERE user_id = $1", user_id
                )
                await connection.execute(
                    "DELETE FROM employees WHERE restaurant_id = $1", restaurant_id
                )

                runtime = await asyncpg.connect(
                    **_connection_settings(settings.database_url)
                )
                try:
                    await runtime.execute(
                        "SELECT set_config('app.user_id', $1, false)", str(user_id)
                    )
                    with pytest.raises(asyncpg.PostgresError) as delete_error:
                        await runtime.execute(
                            "DELETE FROM user_sessions WHERE user_id = $1", user_id
                        )
                    with pytest.raises(asyncpg.PostgresError) as update_error:
                        await runtime.execute(
                            "UPDATE user_sessions SET token_hash = 'x' "
                            "WHERE user_id = $1",
                            user_id,
                        )
                    for error in (delete_error, update_error):
                        message = str(error.value).lower()
                        assert "append-only" in message or "permission denied" in message
                finally:
                    await runtime.close()
        finally:
            if user_id is not None:
                await connection.execute(
                    "DELETE FROM audit_log WHERE user_id = $1", user_id
                )
            if restaurant_id is not None:
                await connection.execute(
                    "DELETE FROM audit_log WHERE restaurant_id = $1", restaurant_id
                )
                await connection.execute(
                    "DELETE FROM employees WHERE restaurant_id = $1", restaurant_id
                )
            if user_id is not None:
                await connection.execute(
                    "DELETE FROM onboarding_interactions WHERE user_id = $1", user_id
                )
                await connection.execute(
                    "DELETE FROM user_sessions WHERE user_id = $1", user_id
                )
                await connection.execute("DELETE FROM users WHERE id = $1", user_id)
            if restaurant_id is not None:
                await connection.execute(
                    "DELETE FROM restaurants WHERE id = $1", restaurant_id
                )
            await connection.close()

    asyncio.run(scenario())
