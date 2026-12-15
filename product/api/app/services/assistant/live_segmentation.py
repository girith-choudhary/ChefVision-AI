"""Real-time SAM 3 segmentation for camera frames."""

from __future__ import annotations

import base64
import json
import binascii
import re
import time
import asyncio
from dataclasses import dataclass
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.services.assistant.client import (
    DEFAULT_PROVIDER,
    ModelClientError,
    SAMBoxRecord,
    SAMMaskRecord,
    image_media,
    sam3_segment,
)
from app.services.traces import service as trace_service
from app.services.traces.service import ChatTraceContext


ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_FRAME_BYTES = 4 * 1024 * 1024
TRACK_TIMEOUT_FRAMES = 15
DEFAULT_TARGET_FPS = 3.0
MIN_TARGET_FPS = 0.5
MAX_TARGET_FPS = 5.0


class FrameSegmentationRequest(BaseModel):
    image: str = Field(description="JPEG, PNG, or WebP data URL from the camera")
    prompt: str = Field(min_length=1, max_length=120, examples=["ingredient package"])
    include_confidence: bool = True
    include_masks: bool = True

    @field_validator("image")
    @classmethod
    def validate_image(cls, value: str) -> str:
        image_type, data = _decode_data_url(value)
        if image_type not in ALLOWED_IMAGE_TYPES:
            raise ValueError("Camera frames must be JPEG, PNG, or WebP")
        if len(data) > MAX_FRAME_BYTES:
            raise ValueError("Camera frames must be 4 MiB or smaller")
        return value


@dataclass(frozen=True)
class _TrackedBox:
    track_id: int
    object_id: int
    left: int
    top: int
    right: int
    bottom: int
    last_frame: int


class _TrackStore:
    def __init__(self) -> None:
        self._tracks: list[_TrackedBox] = []
        self.next_track_id = 1

    def reset(self) -> None:
        self._tracks.clear()

    @staticmethod
    def _iou(left: _TrackedBox, right: SAMBoxRecord) -> float:
        intersection_left = max(left.left, right.left)
        intersection_top = max(left.top, right.top)
        intersection_right = min(left.right, right.right)
        intersection_bottom = min(left.bottom, right.bottom)
        intersection = max(0, intersection_right - intersection_left) * max(
            0,
            intersection_bottom - intersection_top,
        )
        left_area = max(0, left.right - left.left) * max(0, left.bottom - left.top)
        right_area = max(0, right.right - right.left) * max(0, right.bottom - right.top)
        union = left_area + right_area - intersection
        return intersection / union if union else 0

    def assign(self, frame: int, boxes: list[SAMBoxRecord]) -> dict[int, int]:
        assignments: dict[int, int] = {}
        recent_tracks = [
            track for track in self._tracks
            if frame - track.last_frame <= TRACK_TIMEOUT_FRAMES
        ]
        candidates = [
            (self._iou(track, box), index, track.track_id)
            for index, box in enumerate(boxes)
            for track in recent_tracks
            if self._iou(track, box) >= 0.2
        ]
        assigned_boxes: set[int] = set()
        assigned_tracks: set[int] = set()
        for _, box_index, track_id in sorted(candidates, reverse=True):
            if box_index in assigned_boxes or track_id in assigned_tracks:
                continue
            assignments[boxes[box_index].object_id] = track_id
            assigned_boxes.add(box_index)
            assigned_tracks.add(track_id)

        for index, box in enumerate(boxes):
            if index not in assigned_boxes:
                assignments[box.object_id] = self.next_track_id
                self.next_track_id += 1

        self._tracks = [
            _TrackedBox(
                track_id=assignments[box.object_id],
                object_id=box.object_id,
                left=box.left,
                top=box.top,
                right=box.right,
                bottom=box.bottom,
                last_frame=frame,
            )
            for box in boxes
        ]
        return assignments


def _decode_data_url(value: str) -> tuple[str, bytes]:
    match = re.fullmatch(
        r"data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=\s]+)",
        value.strip(),
    )
    if not match:
        raise ValueError("Image must be a JPEG, PNG, or WebP data URL")
    try:
        return match.group(1), base64.b64decode(match.group(2), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Invalid base64 camera frame") from exc


def _detection_payload(
    frame_index: int,
    track_id: int,
    box: SAMBoxRecord,
    mask: SAMMaskRecord | None,
    *,
    include_masks: bool,
    elapsed_ms: int,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "frame": frame_index,
        "track_id": track_id,
        "object_id": box.object_id,
        "box": {
            "x": box.left,
            "y": box.top,
            "width": box.right - box.left,
            "height": box.bottom - box.top,
            "source_width": box.width,
            "source_height": box.height,
        },
        "confidence": box.confidence,
        "latency_ms": elapsed_ms,
    }
    if include_masks and mask is not None:
        payload["mask"] = {
            "origin_x": mask.origin_x,
            "origin_y": mask.origin_y,
            "width": mask.mask.width,
            "height": mask.mask.height,
            "encoding": mask.mask.encoding,
            "svg_path": mask.mask.to_svg_path(),
            "confidence": mask.confidence,
        }
    return payload


def _error_payload(frame_index: int | None, error: Exception) -> dict[str, Any]:
    return {
        "type": "error",
        "frame": frame_index,
        "error": str(error),
        "error_type": type(error).__name__,
    }


async def _traced_sam3_segment(
    session: AsyncSession | None,
    context: ChatTraceContext | None,
    *,
    media: Any,
    prompt: str,
    config: dict[str, Any],
) -> Any:
    """Run one SAM call as the same kind of span used by agent workflows."""

    span = await trace_service.start_llm_span(
        session,
        context,
        name="SAM 3 segmentation",
        message=json.dumps(config, sort_keys=True),
        model=settings.meta_sam_model,
        provider=DEFAULT_PROVIDER.name,
    )
    try:
        result = await sam3_segment(media, prompt, **config)
        await trace_service.finish_llm_span(
            session,
            span,
            output_text=result.raw_output,
            usage=result.usage,
        )
        return result
    except Exception as exc:
        await trace_service.fail_llm_span(session, span, error=exc)
        raise


async def segment_frame(
    request: FrameSegmentationRequest,
    session: AsyncSession | None = None,
) -> dict[str, Any]:
    """Segment one still camera frame and return serializable detections."""

    trace_context = await trace_service.start_chat_turn(
        session,
        request.prompt,
        channel="sam3",
        metadata={"transport": "http", "endpoint": "frame"},
    )
    config = {
        "include_confidence": request.include_confidence,
        "mask_encoding": "one_bit" if request.include_masks else "lossless",
        "timeout": 20,
    }
    started = time.perf_counter()
    media = image_media(request.image)
    try:
        result = await _traced_sam3_segment(
            session,
            trace_context,
            media=media,
            prompt=request.prompt,
            config=config,
        )
    except Exception as exc:
        await trace_service.fail_chat_turn(session, trace_context, error=exc)
        raise

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    frame = result.frames[-1] if result.frames else None
    if frame is None:
        payload = {
            "type": "segmentation",
            "frame": 0,
            "detections": [],
            "latency_ms": elapsed_ms,
            "usage": result.usage,
        }
        await trace_service.finish_chat_turn(
            session,
            trace_context,
            reply=json.dumps(payload, sort_keys=True),
        )
        return payload

    masks_by_object = {mask.object_id: mask for mask in frame.masks}
    detections = [
        _detection_payload(
            frame.frame,
            box.object_id,
            box,
            masks_by_object.get(box.object_id),
            include_masks=request.include_masks,
            elapsed_ms=elapsed_ms,
        )
        for box in frame.boxes
    ]
    payload = {
        "type": "segmentation",
        "frame": frame.frame,
        "detections": detections,
        "latency_ms": elapsed_ms,
        "usage": result.usage,
    }
    await trace_service.finish_chat_turn(
        session,
        trace_context,
        reply=json.dumps(payload, sort_keys=True),
    )
    return payload


async def live_segmentation_session(
    websocket: WebSocket,
    session: AsyncSession | None = None,
) -> None:
    """Receive JSON control messages and binary camera frames over one socket."""

    trace_context: ChatTraceContext | None = None
    call_count = 0
    had_error = False

    async def finish_websocket_trace() -> None:
        nonlocal trace_context
        if trace_context is None:
            return

        if had_error:
            await trace_service.fail_chat_turn(
                session,
                trace_context,
                error=RuntimeError("One or more SAM 3 calls failed"),
            )
        else:
            await trace_service.finish_chat_turn(
                session,
                trace_context,
                reply=json.dumps({"calls": call_count}, sort_keys=True),
            )
        trace_context = None

    await websocket.accept()
    prompt = "ingredient package"
    include_masks = True
    include_confidence = True
    frame_index = 0
    target_fps = DEFAULT_TARGET_FPS
    latest_frame: bytes | None = None
    frame_available = asyncio.Event()
    tracks = _TrackStore()
    semaphore = asyncio.Semaphore(1)

    try:
        await websocket.send_json({
            "type": "ready",
            "prompt": prompt,
            "max_frame_bytes": MAX_FRAME_BYTES,
            "target_fps": target_fps,
            "supported_image_types": sorted(ALLOWED_IMAGE_TYPES),
        })
        async def receive_camera_messages() -> None:
            nonlocal frame_index, include_confidence, include_masks, latest_frame, prompt, target_fps, trace_context
            while True:
                message = await websocket.receive()
                if message.get("type") == "websocket.disconnect":
                    return

                if message.get("text") is not None:
                    try:
                        control = json.loads(message["text"])
                    except ValueError:
                        await websocket.send_json(_error_payload(None, ValueError("Invalid JSON control message")))
                        continue

                    message_type = control.get("type", "config")
                    if message_type == "ping":
                        await websocket.send_json({"type": "pong"})
                        continue
                    if message_type not in {"start", "config", "reset"}:
                        await websocket.send_json(_error_payload(None, ValueError(f"Unknown control type: {message_type}")))
                        continue
                    if message_type == "start" and trace_context is None:
                        trace_context = await trace_service.start_chat_turn(
                            session,
                            str(control.get("prompt") or prompt),
                            channel="sam3",
                            metadata={"transport": "websocket", "endpoint": "live"},
                        )
                    if "prompt" in control:
                        new_prompt = str(control["prompt"]).strip()
                        if not new_prompt or len(new_prompt) > 120:
                            await websocket.send_json(_error_payload(None, ValueError("Prompt must be 1-120 characters")))
                            continue
                        if new_prompt != prompt:
                            prompt = new_prompt
                            tracks.reset()
                    if "target_fps" in control:
                        try:
                            requested_fps = float(control["target_fps"])
                        except (TypeError, ValueError):
                            await websocket.send_json(_error_payload(None, ValueError("target_fps must be a number")))
                            continue
                        target_fps = min(MAX_TARGET_FPS, max(MIN_TARGET_FPS, requested_fps))
                    if "include_masks" in control:
                        include_masks = bool(control["include_masks"])
                    if "include_confidence" in control:
                        include_confidence = bool(control["include_confidence"])
                    if message_type == "reset":
                        tracks.reset()
                    await websocket.send_json({
                        "type": "configured",
                        "prompt": prompt,
                        "target_fps": target_fps,
                        "include_masks": include_masks,
                        "include_confidence": include_confidence,
                    })
                    continue

                data = message.get("bytes")
                if data is None:
                    await websocket.send_json(_error_payload(frame_index, ValueError("Expected a binary camera frame")))
                elif len(data) > MAX_FRAME_BYTES:
                    await websocket.send_json(_error_payload(frame_index, ValueError("Camera frame exceeds 4 MiB")))
                else:
                    latest_frame = data
                    frame_available.set()

        async def segment_latest_frames() -> None:
            nonlocal frame_index, latest_frame, call_count, had_error
            while True:
                await frame_available.wait()
                data = latest_frame
                if data is None:
                    frame_available.clear()
                    continue

                current_frame = frame_index
                frame_index += 1
                latest_frame = None
                frame_available.clear()
                image = f"data:image/jpeg;base64,{base64.b64encode(data).decode('ascii')}"
                span = await trace_service.start_llm_span(
                    session,
                    trace_context,
                    name=f"SAM 3 segmentation · frame {current_frame}",
                    message=json.dumps({
                        "prompt": prompt,
                        "include_confidence": include_confidence,
                        "mask_encoding": "one_bit",
                        "timeout": 20,
                    }, sort_keys=True),
                    model=settings.meta_sam_model,
                    provider=DEFAULT_PROVIDER.name,
                )
                elapsed_ms = 0
                try:
                    async with semaphore:
                        started = time.perf_counter()
                        result = await sam3_segment(
                            image_media(image),
                            prompt,
                            include_confidence=include_confidence,
                            mask_encoding="one_bit",
                            timeout=20,
                        )
                    await trace_service.finish_llm_span(
                        session,
                        span,
                        output_text=result.raw_output,
                        usage=result.usage,
                    )
                    call_count += 1
                    elapsed_ms = int((time.perf_counter() - started) * 1000)
                    frame = result.frames[-1] if result.frames else None
                    if frame is None:
                        await websocket.send_json({
                            "type": "segmentation",
                            "frame": current_frame,
                            "prompt": prompt,
                            "detections": [],
                            "latency_ms": elapsed_ms,
                        })
                        continue

                    track_ids = tracks.assign(frame.frame, list(frame.boxes))
                    masks_by_object = {mask.object_id: mask for mask in frame.masks}
                    detections = [
                        _detection_payload(
                            frame.frame,
                            track_ids[box.object_id],
                            box,
                            masks_by_object.get(box.object_id),
                            include_masks=include_masks,
                            elapsed_ms=elapsed_ms,
                        )
                        for box in frame.boxes
                    ]
                    await websocket.send_json({
                        "type": "segmentation",
                        "frame": current_frame,
                        "prompt": prompt,
                        "detections": detections,
                        "latency_ms": elapsed_ms,
                        "usage": result.usage,
                    })
                except (ModelClientError, ValueError) as exc:
                    await trace_service.fail_llm_span(session, span, error=exc)
                    had_error = True
                    await websocket.send_json(_error_payload(current_frame, exc))
                except Exception as exc:
                    await trace_service.fail_llm_span(session, span, error=exc)
                    had_error = True
                    await websocket.send_json(_error_payload(current_frame, exc))
                except asyncio.CancelledError as exc:
                    await trace_service.fail_llm_span(session, span, error=exc)
                    had_error = True
                    raise
                await asyncio.sleep(max(0, 1 / target_fps - elapsed_ms / 1000))

        worker = asyncio.create_task(segment_latest_frames())
        try:
            await receive_camera_messages()
        finally:
            frame_available.set()
            await asyncio.wait({worker}, timeout=1)
            if not worker.done():
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)
            await finish_websocket_trace()
    except WebSocketDisconnect:
        return
    finally:
        if websocket.client_state.name == "CONNECTED":
            await websocket.close()


