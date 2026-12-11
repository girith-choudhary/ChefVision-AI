import asyncio
import contextlib
import heapq
import logging
from datetime import datetime, time, timedelta, timezone

from sqlalchemy import select

from app.core.db import SessionLocal
from app.services.agents import service
from app.services.agents.core.redis_runtime import connect_redis
from app.services.agents.models import AgentRun, AgentSchedule

logger = logging.getLogger(__name__)
SCHEDULE_CHANGES_CHANNEL = "agents:schedules:changed"
_task: asyncio.Task | None = None
_listener_task: asyncio.Task | None = None
_changed = asyncio.Event()
_heap: list[tuple[float, str]] = []
_schedules: dict[str, AgentSchedule] = {}


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _next_due(
    schedule: AgentSchedule,
    last_run_at: datetime | None,
    now: datetime,
) -> datetime | None:
    if schedule.interval_seconds is not None:
        interval = timedelta(seconds=schedule.interval_seconds)
        if last_run_at is None:
            return now
        base = _aware(last_run_at)
        elapsed_intervals = int((now - base) / interval) + 1
        return max(now, base + interval * elapsed_intervals)

    if schedule.daily_at is None:
        return None

    scheduled_time = time(
        schedule.daily_at.hour,
        schedule.daily_at.minute,
        schedule.daily_at.second,
    )
    candidate = datetime.combine(now.date(), scheduled_time, tzinfo=timezone.utc)
    if now >= candidate:
        last_date = None if last_run_at is None else _aware(last_run_at).date()
        if last_date == now.date():
            candidate += timedelta(days=1)
    return candidate


async def _load_schedules() -> None:
    now = datetime.now(timezone.utc)
    loaded: dict[str, AgentSchedule] = {}
    heap: list[tuple[float, str]] = []

    async with SessionLocal() as session:
        schedules = list(
            await session.scalars(
                select(AgentSchedule).where(AgentSchedule.enabled.is_(True))
            )
        )
        for schedule in schedules:
            last_run_at = await session.scalar(
                select(AgentRun.created_at)
                .where(
                    AgentRun.trigger_type == "schedule",
                    AgentRun.trigger_name == schedule.name,
                )
                .order_by(AgentRun.created_at.desc())
                .limit(1)
            )
            due = _next_due(schedule, last_run_at, now)
            if due is not None:
                loaded[schedule.name] = schedule
                heapq.heappush(heap, (due.timestamp(), schedule.name))

    global _schedules, _heap
    _schedules = loaded
    _heap = heap


async def _trigger(schedule: AgentSchedule, due: datetime) -> None:
    redis = await connect_redis()
    if redis is None:
        return

    lock_key = f"agents:schedule:{schedule.id}:{int(due.timestamp())}"
    if not await redis.set(lock_key, "1", nx=True, px=15_000):
        return

    try:
        async with SessionLocal() as session:
            await service.trigger_agent(
                session,
                schedule.agent_name,
                restaurant_id=schedule.restaurant_id,
                payload={**schedule.payload, "schedule_name": schedule.name},
                trigger_type="schedule",
                trigger_name=schedule.name,
            )
    except Exception as exc:
        logger.warning("Scheduled agent %s failed: %s", schedule.name, exc)
        retry_at = datetime.now(timezone.utc) + timedelta(seconds=60)
        heapq.heappush(_heap, (retry_at.timestamp(), schedule.name))
    else:
        now = datetime.now(timezone.utc)
        last_run_at = await _latest_run(schedule.name)
        next_due = _next_due(schedule, last_run_at, now)
        if next_due is not None:
            heapq.heappush(_heap, (next_due.timestamp(), schedule.name))


async def _latest_run(schedule_name: str) -> datetime | None:
    async with SessionLocal() as session:
        return await session.scalar(
            select(AgentRun.created_at)
            .where(
                AgentRun.trigger_type == "schedule",
                AgentRun.trigger_name == schedule_name,
            )
            .order_by(AgentRun.created_at.desc())
            .limit(1)
        )


async def _listen_for_changes() -> None:
    redis = await connect_redis()
    if redis is None:
        return

    pubsub = redis.pubsub()
    await pubsub.subscribe(SCHEDULE_CHANGES_CHANNEL)
    try:
        async for message in pubsub.listen():
            if message.get("type") == "message":
                _changed.set()
    except asyncio.CancelledError:
        raise
    finally:
        with contextlib.suppress(Exception):
            await pubsub.close()


async def _loop() -> None:
    await _load_schedules()
    while True:
        timeout = 86_400.0
        if _heap:
            timeout = max(0.0, _heap[0][0] - datetime.now(timezone.utc).timestamp())

        try:
            await asyncio.wait_for(_changed.wait(), timeout=timeout)
            _changed.clear()
            await _load_schedules()
            continue
        except TimeoutError:
            pass

        now = datetime.now(timezone.utc)
        while _heap and _heap[0][0] <= now.timestamp():
            due_epoch, schedule_name = heapq.heappop(_heap)
            schedule = _schedules.get(schedule_name)
            if schedule is not None:
                due = datetime.fromtimestamp(due_epoch, timezone.utc)
                await _trigger(schedule, due)


async def notify_schedule_changed() -> None:
    redis = await connect_redis()
    if redis is not None:
        await redis.publish(SCHEDULE_CHANGES_CHANNEL, "changed")


async def start_scheduler() -> None:
    global _task, _listener_task
    if _task is None or _task.done():
        _task = asyncio.create_task(_loop(), name="agents-scheduler")
    if _listener_task is None or _listener_task.done():
        _listener_task = asyncio.create_task(
            _listen_for_changes(),
            name="agents-schedule-listener",
        )


async def stop_scheduler() -> None:
    global _task, _listener_task
    for task in (_task, _listener_task):
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
    _task = None
    _listener_task = None
