import json
import logging
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)
_redis: Any | None = None


async def connect_redis() -> Any | None:
    global _redis
    if _redis is not None:
        return _redis
    try:
        import redis.asyncio as redis

        client = redis.from_url(settings.redis_url, decode_responses=True)
        await client.ping()
        await client.xgroup_create(
            settings.agents_redis_stream,
            "agents",
            id="0",
            mkstream=True,
        )
        _redis = client
        logger.info("Connected to Redis agents runtime")
        return _redis
    except Exception as exc:
        logger.warning("Redis agents runtime unavailable: %s", exc)
        return None


def get_redis() -> Any | None:
    return _redis


async def close_redis() -> None:
    global _redis
    if _redis is not None:
        await _redis.aclose()
        _redis = None


async def enqueue_agent_job(job: dict[str, Any]) -> None:
    redis = await connect_redis()
    if redis is None:
        raise RuntimeError("Redis is unavailable")
    await redis.xadd(
        settings.agents_redis_stream,
        {"job": json.dumps(job, default=str)},
    )
