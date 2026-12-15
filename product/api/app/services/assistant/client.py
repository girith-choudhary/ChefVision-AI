"""Clients for the hosted Meta and SubQ model APIs."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, AsyncIterator, Literal

import httpx
from meta_sam_parser import SegmentationMask, decode_mask_to_raster, decode_mask_to_svg_path

from app.core.config import settings


SAMModel = Literal["sam-3.1"]
MaskEncoding = Literal["lossless", "one_bit"]
PropagationDirection = Literal["forward", "backward", "both"]


class ModelClientError(RuntimeError):
    """Raised when a model provider returns a response that cannot be used."""


@dataclass(frozen=True)
class MetaProvider:
    name: str
    api_key: str
    base_url: str
    model: str

    @property
    def responses_url(self) -> str:
        return f"{self.base_url.rstrip('/')}/responses"


def default_meta_provider() -> MetaProvider:
    return MetaProvider(
        name="meta",
        api_key=settings.meta_api,
        base_url=settings.meta_base_url,
        model=settings.meta_model,
    )


DEFAULT_PROVIDER = default_meta_provider()


def _meta_headers(provider: MetaProvider, *, stream: bool) -> dict[str, str]:
    if not provider.api_key:
        raise ModelClientError("Meta Model API key is not configured")

    headers = {
        "Authorization": f"Bearer {provider.api_key}",
        "Content-Type": "application/json",
    }
    if stream:
        headers["Accept"] = "text/event-stream"
    return headers


def _meta_payload(
    provider: MetaProvider,
    message: str,
    *,
    system: str | None = None,
    tools: list[dict[str, Any]] | None = None,
    stream: bool,
    temperature: float,
    max_output_tokens: int,
) -> dict[str, Any]:
    input_value: list[dict[str, str]] = []
    if system:
        input_value.append({"role": "system", "content": system})
    input_value.append({"role": "user", "content": message})

    payload: dict[str, Any] = {
        "model": provider.model,
        "input": input_value,
        "stream": stream,
        "temperature": temperature,
        "max_output_tokens": max_output_tokens,
        "top_p": 1,
        "reasoning": {"effort": "low"},
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    return payload


def extract_meta_output_text(event: dict[str, Any]) -> str:
    output = event.get("response", {}).get("output") or event.get("output") or []
    if isinstance(output, list):
        text = "".join(
            part.get("text", "")
            for item in output
            if isinstance(item, dict) and item.get("type") == "message"
            for part in item.get("content", [])
            if isinstance(part, dict) and part.get("type") == "output_text"
        )
        if text:
            return text
    return event.get("content", "") if isinstance(event.get("content"), str) else ""


@dataclass(frozen=True)
class MetaToolCall:
    id: str
    name: str
    arguments: str


@dataclass(frozen=True)
class MetaLLMResult:
    text: str
    tool_calls: tuple[MetaToolCall, ...]
    usage: dict[str, Any] | None
    response: dict[str, Any]


async def meta_llm(
    message: str,
    *,
    provider: MetaProvider = DEFAULT_PROVIDER,
    system: str | None = None,
    tools: list[dict[str, Any]] | None = None,
    temperature: float = 1,
    max_output_tokens: int = 32000,
    timeout: float = 45,
) -> MetaLLMResult:
    """Call the Meta Responses API and return text plus optional tool calls."""

    payload = _meta_payload(
        provider,
        message,
        system=system,
        tools=tools,
        stream=False,
        temperature=temperature,
        max_output_tokens=max_output_tokens,
    )
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            provider.responses_url,
            headers=_meta_headers(provider, stream=False),
            json=payload,
        )
        response.raise_for_status()
        event: dict[str, Any] = response.json()

    output = event.get("response", {}).get("output") or event.get("output") or []
    tool_calls = tuple(
        MetaToolCall(
            id=str(item.get("id", "")),
            name=str(item.get("name", "")),
            arguments=str(item.get("arguments") or "{}"),
        )
        for item in output
        if isinstance(item, dict) and item.get("type") == "function_call"
    )
    usage = event.get("response", {}).get("usage") or event.get("usage")
    return MetaLLMResult(
        text=extract_meta_output_text(event),
        tool_calls=tool_calls,
        usage=usage if isinstance(usage, dict) else None,
        response=event,
    )


@dataclass(frozen=True)
class MetaLLMStreamEvent:
    kind: Literal["delta", "final"]
    text: str
    usage: dict[str, Any] | None = None


async def stream_meta_llm(
    message: str,
    *,
    provider: MetaProvider = DEFAULT_PROVIDER,
    system: str | None = None,
    temperature: float = 1,
    max_output_tokens: int = 32000,
) -> AsyncIterator[MetaLLMStreamEvent]:
    """Stream text from the Meta Responses API as normalized events."""

    payload = _meta_payload(
        provider,
        message,
        system=system,
        stream=True,
        temperature=temperature,
        max_output_tokens=max_output_tokens,
    )
    parts: list[str] = []
    final_event: dict[str, Any] | None = None

    async with httpx.AsyncClient(timeout=None) as client:
        async with client.stream(
            "POST",
            provider.responses_url,
            headers=_meta_headers(provider, stream=True),
            json=payload,
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data: "):
                    continue
                raw = line[6:].strip()
                if raw == "[DONE]":
                    break
                try:
                    event: dict[str, Any] = json.loads(raw)
                except ValueError:
                    continue

                event_type = event.get("type", "")
                if event_type == "response.output_text.delta":
                    delta = event.get("delta", "")
                    if delta:
                        parts.append(delta)
                        yield MetaLLMStreamEvent("delta", delta)
                elif event_type == "response.output_text.done":
                    text = event.get("part", {}).get("text", "")
                    if text:
                        parts.append(text)
                elif event_type == "response.completed":
                    final_event = event

    response = (final_event or {}).get("response", {})
    final_text = extract_meta_output_text(final_event or {}) or "".join(parts)
    usage = response.get("usage")
    yield MetaLLMStreamEvent(
        "final",
        final_text.strip() or "Empty response.",
        usage if isinstance(usage, dict) else None,
    )


@dataclass(frozen=True)
class SAMBox:
    left: int
    top: int
    right: int
    bottom: int


@dataclass(frozen=True)
class SAMPoint:
    x: int
    y: int
    positive: bool = True


@dataclass(frozen=True)
class SAMObjectPrompt:
    object_id: int
    frame: int = 0
    boxes: tuple[SAMBox, ...] = ()
    points: tuple[SAMPoint, ...] = ()


@dataclass(frozen=True)
class SAMMedia:
    content: dict[str, str]


def image_media(image_url: str) -> SAMMedia:
    return SAMMedia({"type": "input_image", "image_url": image_url})


def video_media(video_url: str | None = None, file_id: str | None = None) -> SAMMedia:
    if bool(video_url) == bool(file_id):
        raise ModelClientError("Provide either a video URL or a Files API file ID")
    return SAMMedia(
        {"type": "input_video", "video_url": video_url}
        if video_url
        else {"type": "input_video", "file_id": file_id or ""}
    )


def build_sam_object_prompt(objects: list[SAMObjectPrompt], size: tuple[int, int]) -> str:
    """Build SAM 3.1 visual object prompts from boxes and points."""

    width, height = size
    blocks: list[str] = []
    for object_prompt in sorted(objects, key=lambda item: (item.frame, item.object_id)):
        prompt_parts = [
            f"<|box;x1={box.left};y1={box.top};x2={box.right - 1};y2={box.bottom - 1};"
            f"w={width};h={height}|>"
            for box in object_prompt.boxes
        ]
        prompt_parts.extend(
            f"{'' if point.positive else '-'}<|point;x={point.x};y={point.y};"
            f"w={width};h={height}|>"
            for point in object_prompt.points
        )
        if not prompt_parts or len(prompt_parts) > 1 and object_prompt.boxes:
            raise ModelClientError("A SAM object prompt accepts one box plus optional points")
        blocks.append(f"<{object_prompt.frame}f>{object_prompt.object_id}{''.join(prompt_parts)}")
    return "".join(blocks)


@dataclass(frozen=True)
class SAMBoxRecord:
    object_id: int
    left: int
    top: int
    right: int
    bottom: int
    width: int
    height: int
    confidence: float | None


@dataclass(frozen=True)
class SAMMaskPayload:
    height: int
    width: int
    encoding: MaskEncoding
    payload: str

    def to_raster(self) -> bytes:
        return decode_mask_to_raster(
            SegmentationMask(
                encoding=self.encoding,
                payload=self.payload,
                width=self.width,
                height=self.height,
            )
        )

    def to_svg_path(self) -> str:
        return decode_mask_to_svg_path(
            SegmentationMask(
                encoding=self.encoding,
                payload=self.payload,
                width=self.width,
                height=self.height,
            )
        )


@dataclass(frozen=True)
class SAMMaskRecord:
    object_id: int
    origin_x: int
    origin_y: int
    mask: SAMMaskPayload
    confidence: float | None


@dataclass(frozen=True)
class SAMFrame:
    frame: int
    boxes: tuple[SAMBoxRecord, ...]
    masks: tuple[SAMMaskRecord, ...]


@dataclass(frozen=True)
class SAMSegmentationResult:
    raw_output: str
    frames: tuple[SAMFrame, ...]
    usage: dict[str, Any] | None
    response: dict[str, Any]


def _sam_confidence(value: str | None) -> float | None:
    return float(value) if value is not None else None


def parse_sam_output(raw_output: str) -> tuple[SAMFrame, ...]:
    """Parse SAM 3.1 output text into box and complete mask payload records."""

    box_token = (
        r"<\|box;x1=(-?\d+);y1=(-?\d+);x2=(-?\d+);y2=(-?\d+);w=(\d+);h=(\d+)"
        r"(?:;c=([0-9]+(?:\.[0-9]+)?))?\|>"
    )
    mask_token = (
        r"<\|mask;x=(\d+);y=(\d+)(?:;c=([0-9]+(?:\.[0-9]+))?);"
        r"data=(\d+),(\d+),([~!][^\|>]+)\|>"
    )
    record_pattern = rf"(\d+){box_token}\s*{mask_token}"
    frames: list[SAMFrame] = []

    for line in raw_output.splitlines():
        if not line.strip():
            continue
        frame_part, _, records_part = line.partition(">")
        if not line.startswith("<") or not frame_part.endswith("f"):
            raise ModelClientError(f"Invalid SAM output line: {line[:100]}")
        try:
            frame_index = int(frame_part.removeprefix("<").removesuffix("f"))
        except ValueError as exc:
            raise ModelClientError(f"Invalid SAM frame marker: {frame_part}") from exc

        boxes: list[SAMBoxRecord] = []
        masks: list[SAMMaskRecord] = []
        for match in re.findall(record_pattern, records_part):
            (
                object_id,
                left,
                top,
                right,
                bottom,
                width,
                height,
                box_confidence,
                origin_x,
                origin_y,
                mask_confidence,
                mask_height,
                mask_width,
                payload,
            ) = match
            boxes.append(
                SAMBoxRecord(
                    object_id=int(object_id),
                    left=int(left),
                    top=int(top),
                    right=int(right),
                    bottom=int(bottom),
                    width=int(width),
                    height=int(height),
                    confidence=_sam_confidence(box_confidence),
                )
            )
            masks.append(
                SAMMaskRecord(
                    object_id=int(object_id),
                    origin_x=int(origin_x),
                    origin_y=int(origin_y),
                    mask=SAMMaskPayload(
                        height=int(mask_height),
                        width=int(mask_width),
                        encoding="lossless" if payload.startswith("~") else "one_bit",
                        payload=payload,
                    ),
                    confidence=_sam_confidence(mask_confidence),
                )
            )
        frames.append(SAMFrame(frame_index, tuple(boxes), tuple(masks)))
    return tuple(frames)


async def sam3_segment(
    media: SAMMedia,
    prompt: str | list[SAMObjectPrompt],
    *,
    size: tuple[int, int] | None = None,
    provider: MetaProvider = DEFAULT_PROVIDER,
    model: str = settings.meta_sam_model,
    mask_encoding: MaskEncoding = "one_bit",
    include_confidence: bool = False,
    propagation_direction: PropagationDirection | None = None,
    timeout: float = 120,
) -> SAMSegmentationResult:
    """Segment an image or video with a concept phrase or object prompts."""

    if isinstance(prompt, str):
        prompt_text = prompt
        if "<|" in prompt_text or "<0f>" in prompt_text:
            raise ModelClientError("A SAM concept prompt cannot contain SAM protocol tokens")
        if size is not None:
            raise ModelClientError("size is only used with SAM object prompts")
    else:
        if size is None:
            raise ModelClientError("size is required for SAM object prompts")
        prompt_text = build_sam_object_prompt(prompt, size)

    metadata: dict[str, str] = {
        "mask_encoding": mask_encoding,
        "include_confidence": "true" if include_confidence else "false",
    }
    if propagation_direction:
        metadata["propagation_direction"] = propagation_direction

    payload = {
        "model": model,
        "input": [{
            "type": "message",
            "role": "user",
            "content": [{"type": "input_text", "text": prompt_text}, media.content],
        }],
        "stream": True,
        "metadata": metadata,
    }
    parts: list[str] = []
    final_event: dict[str, Any] | None = None
    async with httpx.AsyncClient(timeout=timeout) as client:
        async with client.stream(
            "POST",
            provider.responses_url,
            headers=_meta_headers(provider, stream=True),
            json=payload,
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data: "):
                    continue
                raw = line[6:].strip()
                if raw == "[DONE]":
                    break
                try:
                    event: dict[str, Any] = json.loads(raw)
                except ValueError:
                    continue
                if event.get("type") == "response.output_text.delta":
                    parts.append(event.get("delta", ""))
                elif event.get("type") == "response.completed":
                    final_event = event

    raw_output = "".join(parts)
    response_json = (final_event or {}).get("response", {})
    usage = response_json.get("usage")
    return SAMSegmentationResult(
        raw_output=raw_output,
        frames=parse_sam_output(raw_output),
        usage=usage if isinstance(usage, dict) else None,
        response=response_json,
    )


async def subq_systemone(
    state: str,
    questions: dict[str, Any],
    *,
    model: str | None = None,
    timeout: float = 8,
) -> dict[str, Any]:
    """Call SubQ System One for constrained classification and decision tasks."""

    if not settings.subq_api_key:
        raise ModelClientError("SubQ API key is not configured")
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            f"{settings.subq_base_url.rstrip('/')}/systemone",
            headers={
                "Authorization": f"Bearer {settings.subq_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model or settings.subq_decision_model,
                "state": state,
                "questions": questions,
            },
        )
        response.raise_for_status()
        return response.json()


async def subq_chat_completion(
    system: str,
    user: str,
    *,
    model: str | None = None,
    timeout: float = 60,
) -> dict[str, Any]:
    """Call SubQ's OpenAI-compatible chat completions endpoint."""

    if not settings.subq_api_key:
        raise ModelClientError("SubQ API key is not configured")
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            f"{settings.subq_base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {settings.subq_api_key}"},
            json={
                "model": model or settings.subq_decision_model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "response_format": {"type": "json_object"},
            },
        )
        response.raise_for_status()
        return response.json()
