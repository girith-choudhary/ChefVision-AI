from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.services.assistant.ai_tool import ai_tool
from app.services.agents import service
from app.services.agents.schemas import (
    AgentEventIn,
    AgentScheduleIn,
    AgentSpec,
    AgentTriggerIn,
)

router = APIRouter(tags=["agents"])


@router.get("")
@ai_tool(description="List stored background AgentSpec definitions", name="list_background_agents")
async def get_agents(session: AsyncSession = Depends(get_session)):
    return {"agents": await service.list_agent_specs(session)}


@router.post("")
@ai_tool(description="Create a new background agent from a ChefVision AgentSpec", name="create_agent_spec")
async def create_agent(payload: AgentSpec, session: AsyncSession = Depends(get_session)):
    try:
        return await service.create_agent_spec(session, payload.model_dump(mode="json"))
    except service.AgentValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.put("/{agent_name}/spec")
@ai_tool(description="Create a new version of a background AgentSpec", name="update_agent_spec")
async def update_agent_spec(
    agent_name: str,
    payload: AgentSpec,
    session: AsyncSession = Depends(get_session),
):
    try:
        return await service.create_agent_spec_version(
            session,
            agent_name,
            payload.model_dump(mode="json"),
        )
    except service.AgentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown agent: {agent_name}") from exc
    except service.AgentValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/{agent_name}/trigger")
@ai_tool(description="Start a background agent run by agent name", name="trigger_background_agent")
async def trigger_agent(
    agent_name: str,
    payload: AgentTriggerIn,
    session: AsyncSession = Depends(get_session),
):
    try:
        return await service.trigger_agent(
            session,
            agent_name,
            restaurant_id=payload.restaurant_id,
            payload=payload.payload,
        )
    except service.AgentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown agent: {agent_name}") from exc
    except service.AgentRuntimeUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/events")
async def publish_agent_event(
    payload: AgentEventIn,
    session: AsyncSession = Depends(get_session),
):
    try:
        return await service.publish_event(
            session,
            payload.event_type,
            restaurant_id=payload.restaurant_id,
            payload=payload.payload,
        )
    except service.AgentRuntimeUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/runs")
@ai_tool(description="List recent background agent runs", name="list_agent_runs")
async def list_agent_runs(
    limit: int = Query(default=50, le=200),
    session: AsyncSession = Depends(get_session),
):
    return {"runs": await service.list_runs(session, limit=limit)}


@router.get("/runs/{run_id}")
@ai_tool(description="Read status, result, and error details for one background agent run", name="get_agent_run")
async def get_agent_run(
    run_id: str,
    session: AsyncSession = Depends(get_session),
):
    try:
        run = await service.get_run(session, run_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if run is None:
        raise HTTPException(status_code=404, detail="Agent run not found")
    return run


@router.get("/schedules")
@ai_tool(description="List background agent schedules", name="list_agent_schedules")
async def get_agent_schedules(session: AsyncSession = Depends(get_session)):
    return {"schedules": await service.list_schedules(session)}


@router.post("/schedules")
@ai_tool(description="Create a daily or interval schedule for a background agent", name="create_agent_schedule")
async def create_agent_schedule(
    payload: AgentScheduleIn,
    session: AsyncSession = Depends(get_session),
):
    try:
        return await service.create_schedule(
            session,
            name=payload.name,
            agent_name=payload.agent_name,
            restaurant_id=payload.restaurant_id,
            daily_at=payload.daily_at,
            interval_seconds=payload.interval_seconds,
            payload=payload.payload,
            enabled=payload.enabled,
        )
    except service.AgentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown agent: {payload.agent_name}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
