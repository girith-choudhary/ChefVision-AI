from typing import Annotated

from fastapi import APIRouter, Depends, File, Header, Request, UploadFile, WebSocket
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.core.auth import get_request_context
from app.core.context import RequestContext
from app.core.db import get_session
from app.services.accounting.document_ingestion import ingest_accounting_document
from app.services.assistant.ai_tool import ai_tool
from app.services.assistant import tools
from app.services.assistant.tool_registry import register_router
from app.services.assistant.voice import voice_session
from app.services.traces import service as trace_service

router = APIRouter(tags=["assistant"])


class ChatIn(BaseModel):
    message: str


class ChatStreamIn(ChatIn):
    page_id: str | None = None
    session_id: UUID | None = None


@router.post("/chat")
@ai_tool(description="Send a restaurant question to the assistant", name="chat")
async def chat(payload: ChatIn, session: AsyncSession = Depends(get_session)):
    return await tools.chat(payload.message, session)


@router.post("/chat/stream")
@ai_tool(description="Stream an assistant response for a restaurant question", name="chat_stream")
async def chat_stream(
    payload: ChatStreamIn,
    request: Request,
    session: AsyncSession = Depends(get_session),
    authorization: Annotated[str | None, Header()] = None,
):
    """SSE stream: `data: {"delta": ...}` chunks, then `data: {"done": true, ...}`."""
    tool_headers: dict[str, str] = {}
    if authorization:
        tool_headers["Authorization"] = authorization

    return StreamingResponse(
        tools.stream_chat(
            payload.message,
            session,
            app=request.app,
            page_id=payload.page_id,
            conversation_id=payload.session_id,
            headers=tool_headers or None,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/upload")
@ai_tool(description="Upload a restaurant image, file, or document for classification and processing", name="upload_document")
async def upload_document(
    context: RequestContext = Depends(get_request_context),
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
):
    return await ingest_accounting_document(
        session,
        restaurant_id=context.restaurant_id,
        upload=file,
        source="assistant",
    )


@router.websocket("/voice")
async def voice(
    websocket: WebSocket,
    session: AsyncSession = Depends(get_session),
):
    await voice_session(websocket, session, websocket.app)


register_router(router)


@router.get("/sessions")
async def list_sessions(
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return await trace_service.get_chat_sessions(
        session, restaurant_id=context.restaurant_id
    )


@router.post("/sessions/{conversation_id}/infer-title")
async def infer_session_title(
    conversation_id: UUID,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    title = await tools.infer_session_title(
        session, conversation_id, restaurant_id=context.restaurant_id
    )
    return {"id": str(conversation_id), "title": title}
