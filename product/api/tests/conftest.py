from app.core.config import settings


def pytest_configure(config):
    settings.auth_jwt_secret = "pytest-secret-at-least-32-bytes-long"
    settings.auth_jwt_algorithm = "HS256"
    settings.auth_jwt_issuer = ""
    settings.auth_jwt_audience = ""
    settings.database_null_pool = True
