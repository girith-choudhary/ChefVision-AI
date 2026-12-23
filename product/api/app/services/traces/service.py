import logging
import time
import traceback
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.context import current_request_context
from app.services.traces.models import AIConversation, AIMessage, AISpan, AITrace

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ChatTraceContext:
    trace_id: uuid.UUID
    conversation_id: uuid.UUID
    input_message_id: uuid.UUID
    channel: str


@dataclass(frozen=True)
class SpanContext:
    span_id: uuid.UUID
    trace_id: uuid.UUID


def _latency_ms(started_at: datetime) -> int:
    return max(0, int((datetime.now(UTC) - started_at).total_seconds() * 1000))


async def _safe_commit(session: AsyncSession) -> bool:
    try:
        await session.commit()
        return True
    except Exception:
        logger.exception("Failed to commit AI trace data")
        try:
            await session.rollback()
        except Exception:
            logger.exception("Failed to roll back AI trace session")
        return False


async def start_chat_turn(
    session: AsyncSession | None,
    message: str,
    *,
    channel: str = "chat",
    conversation_id: uuid.UUID | None = None,
    metadata: dict | None = None,
    restaurant_id: int | None = None,
) -> ChatTraceContext | None:
    if session is None:
        return None

    try:
        context = current_request_context()
        scoped_restaurant_id = (
            restaurant_id
            if restaurant_id is not None
            else (context.restaurant_id if context else None)
        )
        conversation = await session.get(AIConversation, conversation_id) if conversation_id else None
        # Never resume a conversation owned by another tenant; fall through and
        # start a fresh conversation for the current tenant instead.
        if conversation is not None and conversation.restaurant_id != scoped_restaurant_id:
            conversation = None
        if conversation is None:
            conversation = AIConversation(
                restaurant_id=scoped_restaurant_id,
                channel=channel,
                title=message[:160] or None,
                metadata_=metadata or {},
            )
            session.add(conversation)
        elif conversation.title is None:
            conversation.title = message[:160] or None

        session.add(conversation)
        await session.flush()

        user_message = AIMessage(
            id=uuid.uuid4(),
            conversation_id=conversation.id,
            role="user",
            content=message,
            metadata_=metadata or {},
        )
        trace = AITrace(
            conversation_id=conversation.id,
            status="running",
            input_message_id=user_message.id,
            metadata_=metadata or {},
        )
        session.add_all([user_message, trace])

        if not await _safe_commit(session):
            return None

        return ChatTraceContext(
            trace_id=trace.id,
            conversation_id=conversation.id,
            input_message_id=user_message.id,
            channel=channel,
        )
    except Exception:
        logger.exception("Failed to start AI chat trace")
        try:
            await session.rollback()
        except Exception:
            logger.exception("Failed to roll back AI trace session")
        return None


async def start_llm_span(
    session: AsyncSession | None,
    context: ChatTraceContext | None,
    *,
    name: str,
    message: str,
    model: str,
    provider: str,
) -> SpanContext | None:
    if session is None or context is None:
        return None

    try:
        span = AISpan(
            trace_id=context.trace_id,
            span_kind="llm",
            name=name,
            model=model,
            provider=provider,
            input={"message": message},
        )
        session.add(span)
        if not await _safe_commit(session):
            return None
        return SpanContext(span_id=span.id, trace_id=context.trace_id)
    except Exception:
        logger.exception("Failed to start AI LLM span")
        try:
            await session.rollback()
        except Exception:
            logger.exception("Failed to roll back AI trace session")
        return None


async def finish_llm_span(
    session: AsyncSession | None,
    context: SpanContext | None,
    *,
    output_text: str,
    first_token_ms: int | None = None,
    usage: dict | None = None,
) -> None:
    if session is None or context is None:
        return

    try:
        span = await session.get(AISpan, context.span_id)
        if span is None:
            return

        prompt_tokens = usage.get("prompt_tokens") if usage else None
        completion_tokens = usage.get("completion_tokens") if usage else None
        total_tokens = usage.get("total_tokens") if usage else None
        span.status = "success"
        span.output = {"text": output_text}
        span.completed_at = datetime.now(UTC)
        span.latency_ms = _latency_ms(span.started_at)
        span.prompt_tokens = int(prompt_tokens) if prompt_tokens is not None else None
        span.completion_tokens = int(completion_tokens) if completion_tokens is not None else None
        span.total_tokens = int(total_tokens) if total_tokens is not None else None
        if first_token_ms is not None:
            span.metadata_ = {**(span.metadata_ or {}), "first_token_ms": first_token_ms}
        await _safe_commit(session)
    except Exception:
        logger.exception("Failed to finish AI LLM span")
        await _safe_commit(session)


async def fail_llm_span(
    session: AsyncSession | None,
    context: SpanContext | None,
    *,
    error: Exception,
) -> None:
    if session is None or context is None:
        return

    try:
        span = await session.get(AISpan, context.span_id)
        if span is None:
            return
        span.status = "error"
        span.error = {
            "message": str(error),
            "type": error.__class__.__name__,
            "traceback": "".join(traceback.format_exception(type(error), error, error.__traceback__)),
        }
        span.completed_at = datetime.now(UTC)
        span.latency_ms = _latency_ms(span.started_at)
        await _safe_commit(session)
    except Exception:
        logger.exception("Failed to mark AI LLM span as failed")
        await _safe_commit(session)


async def finish_chat_turn(
    session: AsyncSession | None,
    context: ChatTraceContext | None,
    *,
    reply: str,
    render_ui: dict | None = None,
) -> uuid.UUID | None:
    if session is None or context is None:
        return None

    try:
        trace = await session.get(AITrace, context.trace_id)
        if trace is None:
            return None

        output_message = AIMessage(
            conversation_id=context.conversation_id,
            role="assistant",
            content=reply,
            metadata_={"render_ui": render_ui} if render_ui is not None else {},
        )
        session.add(output_message)
        await session.flush()

        trace.output_message_id = output_message.id
        trace.status = "success"
        trace.completed_at = datetime.now(UTC)
        trace.latency_ms = _latency_ms(trace.started_at)
        await _safe_commit(session)
        return trace.id
    except Exception:
        logger.exception("Failed to finish AI chat trace")
        await _safe_commit(session)
        return context.trace_id


async def fail_chat_turn(
    session: AsyncSession | None,
    context: ChatTraceContext | None,
    *,
    error: Exception,
) -> None:
    if session is None or context is None:
        return

    try:
        trace = await session.get(AITrace, context.trace_id)
        if trace is None:
            return
        trace.status = "error"
        trace.completed_at = datetime.now(UTC)
        trace.latency_ms = _latency_ms(trace.started_at)
        trace.metadata_ = {
            **(trace.metadata_ or {}),
            "error": {
                "message": str(error),
                "type": error.__class__.__name__,
                "traceback": "".join(traceback.format_exception(type(error), error, error.__traceback__)),
            },
        }
        await _safe_commit(session)
    except Exception:
        logger.exception("Failed to mark AI chat trace as failed")
        await _safe_commit(session)


def _artifact_ids(values: list[uuid.UUID]) -> list[str]:
    return [str(value) for value in values]


def _message_summary(message: AIMessage | None) -> dict | None:
    if message is None:
        return None
    return {
        "id": str(message.id),
        "role": message.role,
        "content": message.content,
        "artifact_ids": _artifact_ids(message.artifact_ids or []),
    }


def _span_summary(span: AISpan) -> dict:
    return {
        "id": str(span.id),
        "parent_span_id": str(span.parent_span_id) if span.parent_span_id else None,
        "span_kind": span.span_kind,
        "name": span.name,
        "status": span.status,
        "model": span.model,
        "provider": span.provider,
        "latency_ms": span.latency_ms,
        "prompt_tokens": span.prompt_tokens,
        "completion_tokens": span.completion_tokens,
        "total_tokens": span.total_tokens,
        "cost_usd": float(span.cost_usd) if span.cost_usd is not None else None,
        "input_artifact_ids": _artifact_ids(span.input_artifact_ids or []),
        "output_artifact_ids": _artifact_ids(span.output_artifact_ids or []),
        "input": span.input,
        "output": span.output,
        "started_at": span.started_at.isoformat(),
        "completed_at": span.completed_at.isoformat() if span.completed_at else None,
    }


async def get_ai_traces(
    session: AsyncSession, *, restaurant_id: int, limit: int = 50
) -> list[dict]:
    scoped_conversations = select(AIConversation.id).where(
        AIConversation.restaurant_id == restaurant_id
    )
    traces = (await session.scalars(
        select(AITrace)
        .where(AITrace.conversation_id.in_(scoped_conversations))
        .order_by(AITrace.started_at.desc())
        .limit(limit)
    )).all()
    if not traces:
        return []

    trace_ids = [trace.id for trace in traces]
    conversation_ids = {trace.conversation_id for trace in traces if trace.conversation_id}
    message_ids = {
        message_id
        for trace in traces
        for message_id in (trace.input_message_id, trace.output_message_id)
        if message_id
    }

    conversations = {
        conversation.id: conversation
        for conversation in (await session.scalars(
            select(AIConversation).where(AIConversation.id.in_(conversation_ids))
        )).all()
    } if conversation_ids else {}
    messages = {
        message.id: message
        for message in (await session.scalars(
            select(AIMessage).where(AIMessage.id.in_(message_ids))
        )).all()
    } if message_ids else {}
    spans = (await session.scalars(
        select(AISpan)
        .where(AISpan.trace_id.in_(trace_ids))
        .order_by(AISpan.started_at)
    )).all()

    spans_by_trace: dict[uuid.UUID, list[AISpan]] = {}
    for span in spans:
        spans_by_trace.setdefault(span.trace_id, []).append(span)

    return [
        {
            "id": str(trace.id),
            "conversation_id": str(trace.conversation_id) if trace.conversation_id else None,
            "channel": conversations[trace.conversation_id].channel if trace.conversation_id in conversations else "chat",
            "conversation_title": conversations[trace.conversation_id].title if trace.conversation_id in conversations else None,
            "status": trace.status,
            "started_at": trace.started_at.isoformat(),
            "completed_at": trace.completed_at.isoformat() if trace.completed_at else None,
            "latency_ms": trace.latency_ms,
            "input": _message_summary(messages.get(trace.input_message_id)),
            "output": _message_summary(messages.get(trace.output_message_id)),
            "input_artifact_ids": _artifact_ids(trace.input_artifact_ids or []),
            "output_artifact_ids": _artifact_ids(trace.output_artifact_ids or []),
            "spans": [_span_summary(span) for span in spans_by_trace.get(trace.id, [])],
        }
        for trace in traces
    ]


async def get_chat_sessions(
    session: AsyncSession, *, restaurant_id: int, limit: int = 100
) -> list[dict]:
    conversations = (await session.scalars(
        select(AIConversation)
        .where(
            AIConversation.restaurant_id == restaurant_id,
            AIConversation.channel.in_(["chat", "voice"]),
        )
        .order_by(AIConversation.created_at.desc())
        .limit(limit)
    )).all()
    if not conversations:
        return []

    conversation_ids = {conversation.id for conversation in conversations}
    traces = (await session.scalars(
        select(AITrace)
        .where(AITrace.conversation_id.in_(conversation_ids))
        .order_by(AITrace.started_at.asc())
    )).all()
    # Every turn of a conversation, oldest first, so clients can restore the
    # full transcript instead of only the latest exchange.
    turns_by_conversation: dict[uuid.UUID, list[AITrace]] = {}
    for trace in traces:
        if trace.conversation_id is not None:
            turns_by_conversation.setdefault(trace.conversation_id, []).append(trace)

    message_ids = {
        message_id
        for turns in turns_by_conversation.values()
        for trace in turns
        for message_id in (trace.input_message_id, trace.output_message_id)
        if message_id
    }
    messages = {
        message.id: message
        for message in (await session.scalars(
            select(AIMessage).where(AIMessage.id.in_(message_ids))
        )).all()
    } if message_ids else {}

    def _turn_payload(trace: AITrace) -> dict:
        return {
            "trace_id": str(trace.id),
            "status": trace.status,
            "started_at": trace.started_at.isoformat(),
            "input": _message_summary(messages.get(trace.input_message_id)),
            "output": _message_summary(messages.get(trace.output_message_id)),
        }

    payload = []
    for conversation in conversations:
        turns = turns_by_conversation.get(conversation.id, [])
        latest_trace = turns[-1] if turns else None
        payload.append({
            "id": str(conversation.id),
            "title": conversation.title,
            "created_at": conversation.created_at.isoformat(),
            "updated_at": conversation.updated_at.isoformat(),
            # Latest-turn fields kept for existing consumers; new clients should
            # read the full transcript from `turns`.
            "trace_id": str(latest_trace.id) if latest_trace else None,
            "status": latest_trace.status if latest_trace else "unknown",
            "input": _message_summary(messages.get(latest_trace.input_message_id)) if latest_trace else None,
            "output": _message_summary(messages.get(latest_trace.output_message_id)) if latest_trace else None,
            "turns": [_turn_payload(trace) for trace in turns],
        })
    return payload
