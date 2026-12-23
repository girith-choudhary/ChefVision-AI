from collections.abc import AsyncIterator
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings
from app.core.context import (
    current_request_context,
    require_current_request_context,
)


class Base(DeclarativeBase):
    pass


def _async_url(url: str) -> str:
    # Neon gives postgresql://; asyncpg needs the +asyncpg scheme.
    normalized = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    parsed = urlsplit(normalized)
    if not parsed.query:
        return normalized
    query = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        if key == "channel_binding":
            continue
        if key == "sslmode":
            key = "ssl"
        query.append((key, value))
    return urlunsplit(
        (parsed.scheme, parsed.netloc, parsed.path, urlencode(query), parsed.fragment)
    )


if settings.database_null_pool:
    engine = create_async_engine(
        _async_url(settings.database_url),
        poolclass=NullPool,
    )
else:
    engine = create_async_engine(
        _async_url(settings.database_url),
        pool_pre_ping=True,
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
        pool_timeout=settings.database_pool_timeout,
        pool_recycle=settings.database_pool_recycle_seconds,
    )
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def assert_unprivileged_runtime_role() -> None:
    """Fail closed if the app connection can bypass tenant RLS."""

    async with SessionLocal() as session:
        row = (
            await session.execute(
                text(
                    "SELECT rolsuper, rolbypassrls FROM pg_roles "
                    "WHERE rolname = current_user"
                )
            )
        ).first()
    if row is None or row[0] or row[1]:
        raise RuntimeError(
            "DATABASE_URL must use a role without SUPERUSER or BYPASSRLS"
        )


async def get_raw_session() -> AsyncIterator[AsyncSession]:
    """Yield a session without tenant settings for authentication lookups."""

    async with SessionLocal() as session:
        await session.execute(
            text(
                "SELECT set_config('app.user_id', '', false), "
                "set_config('app.restaurant_id', '', false), "
                "set_config('app.request_id', '', false), "
                "set_config('app.bypass_rls', 'off', false)"
            )
        )
        await session.commit()
        yield session


@event.listens_for(SessionLocal.class_.sync_session_class, "after_begin")
def _apply_request_scope(session, transaction, connection) -> None:
    """Apply tenant settings to every transaction on a request session."""

    context = current_request_context()
    connection.execute(
        text(
            "SELECT set_config('app.user_id', :user_id, true), "
            "set_config('app.restaurant_id', :restaurant_id, true), "
            "set_config('app.request_id', :request_id, true), "
            "set_config('app.bypass_rls', 'off', true)"
        ),
        {
            "user_id": str(context.user_id) if context else "",
            "restaurant_id": str(context.restaurant_id) if context else "",
            "request_id": context.request_id if context else "",
        },
    )


async def get_session() -> AsyncIterator[AsyncSession]:
    """Yield a request session that fails closed without tenant context."""

    require_current_request_context()
    async with SessionLocal() as session:
        yield session
