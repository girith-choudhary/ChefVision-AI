import json
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.services.agents.core.rabbitmq import publish as publish_to_rabbitmq
from app.services.agents.core.redis_runtime import enqueue_agent_job
from app.services.agents.models import (
    AgentDefinition,
    AgentDefinitionVersion,
    AgentEvent,
    AgentRun,
    AgentSchedule,
)
from app.services.agents.schemas import AgentSpec


class AgentNotFoundError(LookupError):
    pass


class AgentRuntimeUnavailableError(RuntimeError):
    pass


class AgentValidationError(ValueError):
    pass


def _definition_dict(
    definition: AgentDefinition,
    version: AgentDefinitionVersion,
) -> dict[str, Any]:
    spec = AgentSpec.model_validate(version.spec)
    return {
        "id": str(definition.id),
        "name": definition.name,
        "title": definition.title,
        "description": definition.description,
        "status": definition.status,
        "version": version.version,
        "spec": spec.model_dump(mode="json"),
        "event_types": spec.event_types(),
        "created_at": definition.created_at,
        "updated_at": definition.updated_at,
    }


def _run_dict(run: AgentRun) -> dict[str, Any]:
    return {
        "id": str(run.id),
        "name": run.name,
        "trigger_type": run.trigger_type,
        "trigger_name": run.trigger_name,
        "restaurant_id": run.restaurant_id,
        "status": run.status,
        "payload": run.payload,
        "result": run.result,
        "error": run.error,
        "attempts": run.attempts,
        "backend": run.backend,
        "temporal_workflow_id": run.temporal_workflow_id,
        "created_at": run.created_at,
        "updated_at": run.updated_at,
    }


async def trigger_agent(
    session: AsyncSession,
    agent_name: str,
    *,
    restaurant_id: int | None = None,
    payload: dict[str, Any] | None = None,
    trigger_type: str = "manual",
    trigger_name: str | None = None,
) -> dict[str, Any]:
    active_definition = await session.scalar(
        select(AgentDefinition).where(AgentDefinition.name == agent_name)
    )
    if active_definition is None:
        raise AgentNotFoundError(agent_name)

    version = await session.scalar(
        select(AgentDefinitionVersion)
        .where(AgentDefinitionVersion.definition_id == active_definition.id)
        .order_by(AgentDefinitionVersion.version.desc())
        .limit(1)
    )
    if version is None:
        raise AgentNotFoundError(f"{agent_name} has no spec version")

    spec = AgentSpec.model_validate(version.spec)

    run = AgentRun(
        name=agent_name,
        definition_id=active_definition.id,
        spec_version=version.version,
        trigger_type=trigger_type,
        trigger_name=trigger_name,
        restaurant_id=restaurant_id,
        payload=payload or {},
        status="queued",
    )

    job = {
        "run_id": str(run.id),
        "agent": agent_name,
        "restaurant_id": restaurant_id,
        "payload": payload or {},
        "trigger_type": trigger_type,
        "trigger_name": trigger_name,
        "attempts": 0,
    }

    session.add(run)
    await session.commit()
    await session.refresh(run)

    backend = "redis"
    temporal_started = False
    if settings.agents_temporal_enabled:
        from app.services.agents.core.temporal import start_workflow as start_temporal_workflow

        temporal_started = await start_temporal_workflow(job)
        backend = "temporal" if temporal_started else "redis"

    if not temporal_started:
        try:
            await enqueue_agent_job(job)
        except Exception as exc:
            run.status = "failed"
            run.error = f"No agent execution backend available: {exc}"
            await session.commit()
            raise AgentRuntimeUnavailableError(run.error) from exc

    run.backend = backend
    run.temporal_workflow_id = f"agent-run:{run.id}" if temporal_started else None
    return _run_dict(run)


async def publish_event(
    session: AsyncSession,
    event_type: str,
    *,
    restaurant_id: int | None = None,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    event = AgentEvent(
        event_type=event_type,
        restaurant_id=restaurant_id,
        payload=payload or {},
    )

    session.add(event)
    await session.commit()
    await session.refresh(event)
    try:
        await publish_to_rabbitmq(event_type, {**(payload or {}), "restaurant_id": restaurant_id})
        event.status = "published"
        event.error = None
    except Exception as exc:
        event.status = "pending"
        event.error = str(exc)
        raise
    finally:
        await session.commit()

    return {
        "id": str(event.id),
        "event_type": event.event_type,
        "restaurant_id": event.restaurant_id,
        "payload": event.payload,
        "status": event.status,
    }


async def get_run(session: AsyncSession, run_id: str) -> dict[str, Any] | None:
    try:
        run_uuid = uuid.UUID(run_id)
    except ValueError as exc:
        raise ValueError("Invalid run id") from exc
    run = await session.get(AgentRun, run_uuid)
    return None if run is None else _run_dict(run)


async def list_runs(session: AsyncSession, limit: int = 50) -> list[dict[str, Any]]:
    runs = await session.scalars(
        select(AgentRun).order_by(AgentRun.created_at.desc()).limit(limit)
    )
    return [_run_dict(run) for run in runs]


async def list_agent_specs(session: AsyncSession) -> list[dict[str, Any]]:
    definitions = await session.scalars(
        select(AgentDefinition).order_by(AgentDefinition.name)
    )
    agents: list[dict[str, Any]] = []
    for definition in definitions:
        version = await session.scalar(
            select(AgentDefinitionVersion)
            .where(AgentDefinitionVersion.definition_id == definition.id)
            .order_by(AgentDefinitionVersion.version.desc())
            .limit(1)
        )
        if version is None:
            continue
        agents.append(_definition_dict(definition, version))
    return agents


async def create_agent_spec(session: AsyncSession, payload: dict[str, Any]) -> dict[str, Any]:
    try:
        spec = AgentSpec.model_validate(payload)
    except Exception as exc:
        raise AgentValidationError(str(exc)) from exc

    existing = await session.scalar(
        select(AgentDefinition).where(AgentDefinition.name == spec.name)
    )
    if existing is not None:
        raise ValueError(f"Agent already exists: {spec.name}")

    definition = AgentDefinition(
        name=spec.name,
        title=spec.title,
        description=spec.description,
        status=spec.status,
        current_version=1,
    )
    version = AgentDefinitionVersion(definition_id=definition.id, version=1, spec=spec.model_dump(mode="json"))
    session.add_all([definition, version])
    await session.commit()
    await session.refresh(definition)
    await session.refresh(version)
    return _definition_dict(definition, version)


async def create_agent_spec_version(
    session: AsyncSession,
    agent_name: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    definition = await session.scalar(
        select(AgentDefinition).where(AgentDefinition.name == agent_name)
    )
    if definition is None:
        raise AgentNotFoundError(agent_name)

    payload["name"] = definition.name
    try:
        spec = AgentSpec.model_validate(payload)
    except Exception as exc:
        raise AgentValidationError(str(exc)) from exc

    latest_version = await session.scalar(
        select(AgentDefinitionVersion.version)
        .where(AgentDefinitionVersion.definition_id == definition.id)
        .order_by(AgentDefinitionVersion.version.desc())
        .limit(1)
    )
    next_version = (latest_version or 0) + 1
    version = AgentDefinitionVersion(
        definition_id=definition.id,
        version=next_version,
        spec=spec.model_dump(mode="json"),
    )
    definition.current_version = next_version
    definition.title = spec.title
    definition.description = spec.description
    definition.status = spec.status
    session.add(version)
    await session.commit()
    await session.refresh(definition)
    await session.refresh(version)
    return _definition_dict(definition, version)


async def get_agent_spec(session: AsyncSession, agent_name: str) -> dict[str, Any] | None:
    definition = await session.scalar(
        select(AgentDefinition).where(AgentDefinition.name == agent_name)
    )
    if definition is None:
        return None
    version = await session.scalar(
        select(AgentDefinitionVersion)
        .where(AgentDefinitionVersion.definition_id == definition.id)
        .order_by(AgentDefinitionVersion.version.desc())
        .limit(1)
    )
    if version is None:
        return None
    return _definition_dict(definition, version)


async def list_event_agents(session: AsyncSession, event_type: str) -> list[tuple[AgentDefinition, AgentDefinitionVersion, AgentSpec]]:
    definitions = await session.scalars(
        select(AgentDefinition).where(AgentDefinition.status == "active")
    )
    matches: list[tuple[AgentDefinition, AgentDefinitionVersion, AgentSpec]] = []
    for definition in definitions:
        version = await session.scalar(
            select(AgentDefinitionVersion)
            .where(AgentDefinitionVersion.definition_id == definition.id)
            .order_by(AgentDefinitionVersion.version.desc())
            .limit(1)
        )
        if version is None:
            continue
        spec = AgentSpec.model_validate(version.spec)
        if event_type in spec.event_types():
            matches.append((definition, version, spec))
    return matches


async def create_schedule(
    session: AsyncSession,
    *,
    name: str,
    agent_name: str,
    restaurant_id: int | None,
    daily_at: Any | None,
    interval_seconds: int | None,
    payload: dict[str, Any],
    enabled: bool,
) -> dict[str, Any]:
    definition = await session.scalar(
        select(AgentDefinition).where(AgentDefinition.name == agent_name)
    )
    if definition is None:
        raise AgentNotFoundError(agent_name)
    if daily_at is None and interval_seconds is None:
        raise ValueError("A schedule requires daily_at or interval_seconds")

    schedule = AgentSchedule(
        name=name,
        agent_name=agent_name,
        restaurant_id=restaurant_id,
        daily_at=daily_at,
        interval_seconds=interval_seconds,
        payload=payload,
        enabled=enabled,
    )
    session.add(schedule)
    await session.commit()
    await session.refresh(schedule)
    from app.services.agents.core.scheduler import notify_schedule_changed

    await notify_schedule_changed()
    return {
        "id": str(schedule.id),
        "name": schedule.name,
        "agent_name": schedule.agent_name,
        "restaurant_id": schedule.restaurant_id,
        "daily_at": schedule.daily_at,
        "interval_seconds": schedule.interval_seconds,
        "payload": schedule.payload,
        "enabled": schedule.enabled,
    }


async def list_schedules(session: AsyncSession) -> list[dict[str, Any]]:
    schedules = await session.scalars(select(AgentSchedule).order_by(AgentSchedule.name))
    return [
        {
            "id": str(schedule.id),
            "name": schedule.name,
            "agent_name": schedule.agent_name,
            "restaurant_id": schedule.restaurant_id,
            "daily_at": schedule.daily_at,
            "interval_seconds": schedule.interval_seconds,
            "payload": schedule.payload,
            "enabled": schedule.enabled,
        }
        for schedule in schedules
    ]


def _redis_progress_key(run_id: str) -> str:
    return f"agents:progress:{run_id}"


def encode_progress(status: str, data: dict[str, Any]) -> str:
    return json.dumps({"status": status, **data}, default=str)
