from datetime import date, time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.services.assistant.ai_tool import ai_tool
from app.services.timesheet import service

router = APIRouter(tags=["timesheet"])


class ScheduleSetupCreate(BaseModel):
    open_time: str
    close_time: str


class ShiftAssignmentCreate(BaseModel):
    employee_id: int
    notes: str | None = None


class AnnouncementCreate(BaseModel):
    title: str
    body: str
    created_by: str
    priority: str = "normal"
    audience_role: str | None = None


class AnnouncementAcknowledgeCreate(BaseModel):
    employee_id: int


@router.get("/setup")
@ai_tool(description="Read timesheet open and close times with setup state", name="get_timesheet_setup")
async def get_timesheet_setup(session: AsyncSession = Depends(get_session)):
    return await service.get_timesheet_setup(session)


@router.post("/setup")
@ai_tool(description="Create timesheet open and close times", name="create_timesheet_setup")
async def create_timesheet_setup(
    payload: ScheduleSetupCreate,
    session: AsyncSession = Depends(get_session),
):
    try:
        open_time = time.fromisoformat(payload.open_time)
        close_time = time.fromisoformat(payload.close_time)
        if open_time.minute % 15 or close_time.minute % 15:
            raise ValueError("Times must use 15-minute increments")
        return await service.create_timesheet_setup(session, open_time, close_time)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/schedule")
@ai_tool(description="Read a timesheet week schedule with shifts and coverage", name="get_timesheet_schedule")
async def get_timesheet_schedule(
    start_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.get_timesheet_schedule(session, start_date)


@router.post("/weeks/{start_date}")
@ai_tool(description="Create a timesheet week from the restaurant default schedule", name="create_timesheet_week")
async def create_timesheet_week(
    start_date: date,
    session: AsyncSession = Depends(get_session),
):
    try:
        return await service.create_timesheet_week(session, start_date)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/shifts/{shift_id}/assignment")
@ai_tool(description="Assign an employee to an available schedule shift slot", name="assign_shift")
async def assign_shift(
    shift_id: int,
    payload: ShiftAssignmentCreate,
    session: AsyncSession = Depends(get_session),
):
    try:
        return await service.assign_shift(session, shift_id, payload.employee_id, payload.notes)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.delete("/shifts/{shift_id}/assignment")
@ai_tool(description="Remove an employee from a schedule shift slot", name="unassign_shift")
async def unassign_shift(
    shift_id: int,
    session: AsyncSession = Depends(get_session),
):
    try:
        return await service.unassign_shift(session, shift_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/announcements")
@ai_tool(description="Read team announcements, optionally filtered by role", name="list_announcements")
async def list_announcements(
    role: str | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.list_announcements(session, role)


@router.post("/announcements")
@ai_tool(description="Create and publish a team announcement", name="create_announcement")
async def create_announcement(
    payload: AnnouncementCreate,
    session: AsyncSession = Depends(get_session),
):
    try:
        return await service.create_announcement(
            session,
            payload.title,
            payload.body,
            payload.created_by,
            priority=payload.priority,
            audience_role=payload.audience_role,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/announcements/{announcement_id}/acknowledgments")
@ai_tool(description="Acknowledge a team announcement as an employee", name="acknowledge_announcement")
async def acknowledge_announcement(
    announcement_id: int,
    payload: AnnouncementAcknowledgeCreate,
    session: AsyncSession = Depends(get_session),
):
    try:
        return await service.acknowledge_announcement(session, announcement_id, payload.employee_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
