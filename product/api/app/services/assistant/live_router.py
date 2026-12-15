import base64

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, WebSocket, status
import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session

from app.services.assistant.live_segmentation import (
    FrameSegmentationRequest,
    live_segmentation_session,
    segment_frame,
)
from app.services.assistant.client import ModelClientError


router = APIRouter(tags=["live-segmentation"])


@router.post("/sam3/frame")
async def segment_camera_frame(
    request: FrameSegmentationRequest,
    session: AsyncSession = Depends(get_session),
):
    """Segment a single captured camera frame."""
    try:
        return await segment_frame(request, session)
    except (httpx.HTTPError, ModelClientError, ValueError) as exc:
        if isinstance(exc, ModelClientError):
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.post("/sam3/frame/upload")
async def segment_camera_frame_upload(
    file: UploadFile = File(...),
    prompt: str = "ingredient package",
    include_masks: bool = True,
    include_confidence: bool = True,
    session: AsyncSession = Depends(get_session),
):
    """Segment an uploaded JPEG, PNG, or WebP camera frame."""
    content = await file.read()
    if len(content) > 4 * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Camera frame must be 4 MiB or smaller")
    image_type = file.content_type or "image/jpeg"
    if image_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Camera frame must be JPEG, PNG, or WebP")
    request = FrameSegmentationRequest(
        image=f"data:{image_type};base64,{base64.b64encode(content).decode('ascii')}",
        prompt=prompt,
        include_masks=include_masks,
        include_confidence=include_confidence,
    )
    try:
        return await segment_frame(request, session)
    except (httpx.HTTPError, ModelClientError, ValueError) as exc:
        if isinstance(exc, ModelClientError):
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.websocket("/sam3/live")
async def live_segmentation(
    websocket: WebSocket,
    session: AsyncSession = Depends(get_session),
):
    """Continuous WebSocket segmentation for iPhone camera frames."""
    await live_segmentation_session(websocket, session)

