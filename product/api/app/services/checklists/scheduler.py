"""Schedule activation for checklists.

The worker polls every 30 seconds. Each pass takes a PostgreSQL advisory lock so
only one worker evaluates schedules, and a due cron occurrence starts at most one
run per checklist: the run's trigger detail plus its start minute identify the
occurrence. Schedules are interpreted in their own timezone.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import SessionLocal, engine
from app.services.checklists import service
from app.services.checklists.schemas import ChecklistDefinitionDocument

logger = logging.getLogger(__name__)

POLL_SECONDS = 30
_ADVISORY_LOCK_KEY = 0x43484B4C  # "CHKL"
# minute, hour, day of month, month, day of week
_FIELD_RANGES = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 6))

_task: asyncio.Task | None = None


@lru_cache(maxsize=128)
def _field_values(field: str, index: int) -> frozenset[int]:
    """Expand one cron field: ``*``, ``n``, ``*``/``n``-style steps, ranges, lists."""

    low, high = _FIELD_RANGES[index]
    values: set[int] = set()
    for part in field.split(","):
        part = part.strip()
        if not part:
            raise ValueError(f"empty cron field: {field!r}")
        step = 1
        if "/" in part:
            base, step_text = part.split("/", 1)
            step = int(step_text)
            if step <= 0:
                raise ValueError(f"invalid cron step: {part!r}")
        else:
            base = part
        if base == "*":
            start, end = low, high
        elif "-" in base:
            start_text, end_text = base.split("-", 1)
            start, end = int(start_text), int(end_text)
        else:
            start = end = int(base)
            if "/" in part:
                end = high
        if start < low or end > high or start > end:
            raise ValueError(f"cron field out of range: {part!r}")
        values.update(range(start, end + 1, step))
    return frozenset(values)


def cron_matches(expression: str, moment: datetime) -> bool:
    """True when ``moment`` falls in the minute described by a 5-field cron."""

    fields = expression.split()
    if len(fields) != 5:
        raise ValueError("cron must have five fields (minute hour day month weekday)")
    weekday = (moment.weekday() + 1) % 7  # cron numbers Sunday as 0
    current = (moment.minute, moment.hour, moment.day, moment.month, weekday)
    return all(
        value in _field_values(field, index)
        for index, (field, value) in enumerate(zip(fields, current))
    )


async def _bypass_rls(session: AsyncSession) -> None:
    """The scheduler is trusted server code and spans tenants while scanning."""

    await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))


async def _due_definitions() -> list:
    async with SessionLocal() as session:
        await _bypass_rls(session)
        rows = (
            await session.execute(
                text(
                    "SELECT id, restaurant_id, version, definition "
                    "FROM checklist_definitions WHERE active = true "
                    "AND jsonb_array_length("
                    "COALESCE(definition->'activation'->'schedules', '[]'::jsonb)) > 0"
                )
            )
        ).all()
        await session.rollback()
        return rows


async def _already_started(
    session: AsyncSession,
    definition_id: int,
    restaurant_id: int,
    cron: str,
    timezone: str,
    minute_start: datetime,
    minute_end: datetime,
) -> bool:
    found = await session.scalar(
        text(
            "SELECT 1 FROM checklist_runs WHERE definition_id = :definition_id "
            "AND restaurant_id = :restaurant_id AND trigger_source = 'schedule' "
            "AND trigger_detail->>'schedule' = :cron "
            "AND trigger_detail->>'timezone' = :timezone "
            "AND started_at >= :minute_start AND started_at < :minute_end"
        ),
        {
            "definition_id": definition_id,
            "restaurant_id": restaurant_id,
            "cron": cron,
            "timezone": timezone,
            "minute_start": minute_start,
            "minute_end": minute_end,
        },
    )
    return found is not None


async def run_due_schedules(now: datetime | None = None) -> int:
    """Evaluate schedules once. Returns the number of runs started."""

    async with engine.connect() as connection:
        locked = await connection.scalar(
            text("SELECT pg_try_advisory_lock(:key)"), {"key": _ADVISORY_LOCK_KEY}
        )
        if not locked:
            return 0
        try:
            return await _run_pass(now or datetime.now(UTC))
        finally:
            await connection.execute(
                text("SELECT pg_advisory_unlock(:key)"), {"key": _ADVISORY_LOCK_KEY}
            )
            await connection.commit()


async def _run_pass(now: datetime) -> int:
    minute_start = now.replace(second=0, microsecond=0)
    minute_end = minute_start + timedelta(minutes=1)
    started = 0
    for row in await _due_definitions():
        document = ChecklistDefinitionDocument.model_validate(row.definition)
        for schedule in document.activation.schedules:
            try:
                local = now.astimezone(ZoneInfo(schedule.timezone))
                due = cron_matches(schedule.cron, local)
            except (ZoneInfoNotFoundError, ValueError) as exc:
                logger.warning(
                    "Checklist %s has an invalid schedule %r: %s",
                    row.id,
                    schedule.cron,
                    exc,
                )
                continue
            if not due:
                continue
            async with SessionLocal() as session:
                await _bypass_rls(session)
                if await _already_started(
                    session,
                    row.id,
                    row.restaurant_id,
                    schedule.cron,
                    schedule.timezone,
                    minute_start,
                    minute_end,
                ):
                    continue
                try:
                    await service.start_definition_run(
                        session,
                        row.restaurant_id,
                        row.id,
                        row.version,
                        document,
                        None,
                        "schedule",
                        {"schedule": schedule.cron, "timezone": schedule.timezone},
                    )
                    started += 1
                except Exception:
                    await session.rollback()
                    logger.exception("Scheduled checklist %s failed to start", row.id)
    return started


async def _loop() -> None:
    while True:
        try:
            await run_due_schedules()
        except Exception:
            logger.exception("Checklist scheduler pass failed")
        await asyncio.sleep(POLL_SECONDS)


async def start_scheduler() -> None:
    global _task
    if _task is None or _task.done():
        _task = asyncio.create_task(_loop(), name="checklists-scheduler")


async def stop_scheduler() -> None:
    global _task
    if _task is not None:
        _task.cancel()
        try:
            await _task
        except asyncio.CancelledError:
            pass
        _task = None
