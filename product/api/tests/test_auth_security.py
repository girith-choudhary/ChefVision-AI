import jwt

from app.core.config import settings
from app.services.auth.security import create_access_token, hash_password, verify_password


def test_password_hash_round_trip():
    stored = hash_password("correct horse battery staple")

    assert stored != "correct horse battery staple"
    assert verify_password("correct horse battery staple", stored)
    assert not verify_password("wrong password", stored)
    assert not verify_password("anything", None)


def test_create_access_token_uses_configured_secret():
    token = create_access_token("chef", email="chef@example.test")
    claims = jwt.decode(
        token,
        settings.auth_jwt_secret,
        algorithms=[settings.auth_jwt_algorithm],
        options={"verify_aud": False},
    )

    assert claims["sub"] == "chef"
    assert claims["email"] == "chef@example.test"
    assert "exp" in claims
