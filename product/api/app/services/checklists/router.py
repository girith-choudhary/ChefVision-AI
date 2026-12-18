"""HTTP surface for checklist templates, assignments, runs, and todos."""

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_request_context
from app.core.context import RequestContext
from app.core.db import get_session
from app.services.checklists import service
from app.services.checklists.schemas import (
    AssignmentCreate,
    AssignmentOut,
    AssignmentTarget,
    AttachmentOut,
    ChecklistCreate,
    ChecklistOut,
    ChecklistUpdate,
    PendingTodoOut,
    RunCreate,
    RunOut,
    StepSubmit,
)

router = APIRouter(tags=["checklists"])


# Static prefixes are declared before /{checklist_id} so they are not captured
# as a checklist id.


@router.get("", response_model=list[ChecklistOut])
async def list_checklists(
    active: bool | None = None,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    return await service.list_checklists(session, context.restaurant_id, active)


@router.post("", response_model=ChecklistOut, status_code=status.HTTP_201_CREATED)
async def create_checklist(
    payload: ChecklistCreate,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await service.create_checklist(session, context, payload)


@router.get("/pending", response_model=list[PendingTodoOut])
async def list_pending(
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    return await service.list_pending(session, context)


@router.post(
    "/attachments", response_model=AttachmentOut, status_code=status.HTTP_201_CREATED
)
async def upload_attachment(
    file: UploadFile = File(...),
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> dict:
    data = await file.read()
    return await service.create_attachment(session, context, file.content_type, data)


@router.get("/attachments/{attachment_id}")
async def download_attachment(
    attachment_id: int,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> Response:
    content_type, data = await service.get_attachment(
        session, context.restaurant_id, attachment_id
    )
    return Response(content=data, media_type=content_type)


@router.get("/runs", response_model=list[RunOut])
async def list_runs(
    checklist_id: int | None = None,
    run_status: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    return await service.list_runs(
        session, context.restaurant_id, checklist_id, run_status, limit
    )


@router.get("/runs/{run_id}", response_model=RunOut)
async def get_run(
    run_id: int,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await service.get_run(session, context.restaurant_id, run_id)


@router.post("/runs/{run_id}/steps/{step_id}/submit", response_model=RunOut)
async def submit_step(
    run_id: int,
    step_id: str,
    payload: StepSubmit,
    request: Request,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await service.submit_step(
        session, context, request.app, run_id, step_id, payload
    )


@router.post("/runs/{run_id}/steps/{step_id}/claim", response_model=RunOut)
async def claim_step(
    run_id: int,
    step_id: str,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await service.claim_step(session, context, run_id, step_id)


@router.post("/runs/{run_id}/steps/{step_id}/assign", response_model=RunOut)
async def assign_step(
    run_id: int,
    step_id: str,
    target: AssignmentTarget,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await service.assign_step(session, context, run_id, step_id, target)


@router.post("/runs/{run_id}/cancel", response_model=RunOut)
async def cancel_run(
    run_id: int,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await service.cancel_run(session, context, run_id)


@router.get("/{checklist_id}", response_model=ChecklistOut)
async def get_checklist(
    checklist_id: int,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await service.get_checklist(session, context.restaurant_id, checklist_id)


@router.patch("/{checklist_id}", response_model=ChecklistOut)
async def update_checklist(
    checklist_id: int,
    payload: ChecklistUpdate,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await service.update_checklist(session, context, checklist_id, payload)


@router.delete("/{checklist_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_checklist(
    checklist_id: int,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> Response:
    await service.delete_checklist(session, context.restaurant_id, checklist_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{checklist_id}/runs", response_model=RunOut, status_code=status.HTTP_201_CREATED)
async def start_run(
    checklist_id: int,
    payload: RunCreate,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await service.start_run(session, context, checklist_id, payload)


@router.post(
    "/{checklist_id}/assignments",
    response_model=AssignmentOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_assignment(
    checklist_id: int,
    payload: AssignmentCreate,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return await service.add_assignment(session, context, checklist_id, payload)


@router.delete("/{checklist_id}/assignments", status_code=status.HTTP_204_NO_CONTENT)
async def delete_assignment(
    checklist_id: int,
    assignment_id: int,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> Response:
    await service.delete_assignment(
        session, context.restaurant_id, checklist_id, assignment_id
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
