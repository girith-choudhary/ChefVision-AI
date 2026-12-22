from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_request_context
from app.core.context import RequestContext
from app.core.db import get_session
from app.services.assistant.ai_tool import ai_tool
from app.services.traces import service

router = APIRouter(tags=["traces"])


@router.get("/traces")
@ai_tool(description="Read recent AI traces with input, output, status, latency, and spans", name="get_ai_traces")
async def get_ai_traces(
    limit: int = 50,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return await service.get_ai_traces(
        session,
        restaurant_id=context.restaurant_id,
        limit=max(1, min(limit, 200)),
    )
