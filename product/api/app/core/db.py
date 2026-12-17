from collections.abc import AsyncIterator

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
    return url.replace("postgresql://", "postgresql+asyncpg://", 1)


engine = create_async_engine(
    _async_url(settings.database_url),
    pool_pre_ping=not settings.database_null_pool,
    poolclass=NullPool if settings.database_null_pool else None,
)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_raw_session() -> AsyncIterator[AsyncSession]:
    """Yield a session without tenant settings for authentication lookups."""

    async with SessionLocal() as session:
        yield session


@event.listens_for(SessionLocal.class_.sync_session_class, "after_begin")
def _apply_request_scope(session, transaction, connection) -> None:
    """Apply tenant settings to every transaction on a request session."""

    context = current_request_context()
    if context is None:
        return
    connection.execute(
        text(
            "SELECT set_config('app.user_id', :user_id, true), "
            "set_config('app.restaurant_id', :restaurant_id, true), "
            "set_config('app.external_user_id', :external_user_id, true), "
            "set_config('app.request_id', :request_id, true)"
        ),
        {
            "user_id": str(context.user_id),
            "restaurant_id": str(context.restaurant_id),
            "external_user_id": context.external_user_id,
            "request_id": context.request_id,
        },
    )


async def get_session() -> AsyncIterator[AsyncSession]:
    """Yield a request session that fails closed without tenant context."""

    require_current_request_context()
    async with SessionLocal() as session:
        yield session
