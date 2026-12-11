import asyncio
import json
import logging
from typing import Any

from app.core.config import settings
from app.services.agents.core.redis_runtime import connect_redis, close_redis, get_redis
from app.services.agents.core.runtime import execute_run

logger = logging.getLogger(__name__)
_worker_task: asyncio.Task | None = None


async def _process_message(message_id: str, body: str) -> None:
    redis = get_redis()
    if redis is None:
        return

    job: dict[str, Any] = {}
    try:
        job = json.loads(body)
        await execute_run(job["run_id"], settings.agents_max_redis_attempts)
        await redis.xack(settings.agents_redis_stream, "agents", message_id)
    except Exception as exc:
        logger.exception("Agent Redis job failed: %s", exc)
        attempts = int(job.get("attempts", 0)) + 1
        run_id = job.get("run_id", "")
        if run_id and attempts < settings.agents_max_redis_attempts:
            await redis.xadd(
                settings.agents_redis_stream,
                {"job": json.dumps({**job, "attempts": attempts})},
            )
            await redis.xack(settings.agents_redis_stream, "agents", message_id)


async def _run_worker() -> None:
    redis = await connect_redis()
    if redis is None:
        return

    logger.info("Starting Redis agent worker")
    while True:
        try:
            response = await redis.xreadgroup(
                groupname="agents",
                consumername=f"worker-{asyncio.current_task().get_name()}",
                streams={settings.agents_redis_stream: ">"},
                count=1,
                block=60_000,
            )
            for stream_name, messages in response:
                for message_id, fields in messages:
                    await _process_message(message_id, fields.get("job", "{}"))
        except asyncio.CancelledError:
            logger.info("Redis agent worker stopped")
            raise
        except Exception as exc:
            logger.warning("Redis agent worker reconnecting: %s", exc)
            await asyncio.sleep(5)
            await connect_redis()


async def start_worker() -> None:
    global _worker_task
    if _worker_task is None or _worker_task.done():
        _worker_task = asyncio.create_task(_run_worker(), name="agents-redis-worker")


async def stop_worker() -> None:
    global _worker_task
    if _worker_task is not None:
        _worker_task.cancel()
        try:
            await _worker_task
        except asyncio.CancelledError:
            pass
        _worker_task = None
    await close_redis()
