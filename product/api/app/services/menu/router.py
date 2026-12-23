from typing import Any

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Response,
    UploadFile,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_request_context
from app.core.context import RequestContext
from app.core.db import get_session
from app.services.assistant.ai_tool import ai_tool
from app.services.menu import service

router = APIRouter(tags=["menu"])


def _require(value: Any, not_found: str = "Record not found") -> Any:
    if value is None or value == []:
        raise HTTPException(status_code=404, detail=not_found)
    return value


@router.get("")
@ai_tool(description="Read the menu with dishes and costs", name="get_menu")
async def get_menu(
    context: RequestContext = Depends(get_request_context),
    recipe_type: str | None = None,
    active_only: bool = False,
    session: AsyncSession = Depends(get_session),
):
    return await service.get_recipes(
        session,
        restaurant_id=context.restaurant_id,
        recipe_type=recipe_type,
        active_only=active_only,
    )


@router.post("/uploads", status_code=201)
async def upload_menu_files(
    files: list[UploadFile] = File(...),
    parse: bool = True,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    payloads = [
        (file.filename, file.content_type, await file.read()) for file in files
    ]
    return await service.upload_menu(
        session,
        restaurant_id=context.restaurant_id,
        user_id=context.user_id,
        files=payloads,
        parse=parse,
    )


@router.post("/{menu_id}/parse", status_code=202)
async def parse_menu_files(
    menu_id: int,
    background_tasks: BackgroundTasks,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    await service.ensure_menu_for_parse(
        session, menu_id=menu_id, restaurant_id=context.restaurant_id
    )
    background_tasks.add_task(
        service.parse_menu_in_background, menu_id, context.restaurant_id
    )
    return {"menu_id": menu_id, "status": "processing"}


@router.get("/uploads")
async def get_menu_uploads(
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return await service.get_menu_uploads(session, context.restaurant_id)


@router.get("/uploads/{upload_id}/file")
async def download_menu_upload(
    upload_id: int,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    content_type, data = await service.get_menu_upload_file(
        session, context.restaurant_id, upload_id
    )
    return Response(content=data, media_type=content_type)


@router.get("/recipes/{recipe_id}")
@ai_tool(description="Read a recipe with ingredients and calculated serving cost", name="get_recipe_details")
async def get_recipe_details(
    recipe_id: int,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return _require(
        await service.get_recipe_cost_details(
            session, recipe_id, context.restaurant_id
        ),
        "Recipe not found",
    )
