"""AI trace inspection functions for the Data tab."""

from datetime import datetime
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def _require_trace(
    session: AsyncSession, trace_id: UUID, *, restaurant_id: int
) -> dict:
    result = await session.execute(
        text(
            "SELECT t.* FROM ai_traces t "
            "JOIN ai_conversations c ON c.id = t.conversation_id "
            "WHERE t.id = :trace_id AND c.restaurant_id = :restaurant_id"
        ),
        {"trace_id": trace_id, "restaurant_id": restaurant_id},
    )
    row = result.mappings().first()
    if row is None:
        raise HTTPException(404, "Trace not found")
    return dict(row)


async def list_traces(
    session: AsyncSession,
    *,
    restaurant_id: int,
    limit: int,
    offset: int,
    status: str | None,
    conversation_id: UUID | None,
    environment: str | None,
    started_after: datetime | None,
    started_before: datetime | None,
) -> dict:
    """List traces with stable pagination and common observability filters."""
    clauses = [
        "conversation_id IN ("
        "SELECT id FROM ai_conversations WHERE restaurant_id = :restaurant_id)"
    ]
    parameters: dict = {
        "limit": limit,
        "offset": offset,
        "restaurant_id": restaurant_id,
    }
    if status:
        if status not in {"running", "success", "error"}:
            raise HTTPException(400, "Invalid trace status")
        clauses.append("status = :status")
        parameters["status"] = status
    if conversation_id:
        clauses.append("conversation_id = :conversation_id")
        parameters["conversation_id"] = conversation_id
    if environment:
        clauses.append("environment = :environment")
        parameters["environment"] = environment
    if started_after:
        clauses.append("started_at >= :started_after")
        parameters["started_after"] = started_after
    if started_before:
        clauses.append("started_at <= :started_before")
        parameters["started_before"] = started_before

    where = " WHERE " + " AND ".join(clauses)
    total = await session.execute(
        text("SELECT COUNT(*) FROM ai_traces" + where), parameters
    )
    result = await session.execute(
        text(
            "SELECT id, conversation_id, input_message_id, output_message_id, status, "
            "environment, app_version, started_at, completed_at, latency_ms, metadata "
            "FROM ai_traces" + where + " ORDER BY started_at DESC LIMIT :limit OFFSET :offset"
        ),
        parameters,
    )
    traces = [dict(row._mapping) for row in result]
    return {"limit": limit, "offset": offset, "total": total.scalar_one(), "traces": traces}


async def get_trace(
    session: AsyncSession, trace_id: UUID, *, restaurant_id: int
) -> dict:
    """Return a trace with its messages, spans, and scores."""
    trace = await _require_trace(session, trace_id, restaurant_id=restaurant_id)
    spans_result = await session.execute(
        text(
            "SELECT id, parent_span_id, span_kind, name, status, input, output, error, "
            "model, provider, prompt_tokens, completion_tokens, total_tokens, cost_usd, "
            "started_at, completed_at, latency_ms, metadata "
            "FROM ai_spans WHERE trace_id = :trace_id ORDER BY started_at, id"
        ),
        {"trace_id": trace_id},
    )
    scores_result = await session.execute(
        text(
            "SELECT id, span_id, name, value, source, comment, metadata, created_at "
            "FROM ai_scores WHERE trace_id = :trace_id ORDER BY created_at, id"
        ),
        {"trace_id": trace_id},
    )
    messages_result = await session.execute(
        text(
            "SELECT id, role, content, created_at FROM ai_messages "
            "WHERE id IN (:input_message_id, :output_message_id) ORDER BY created_at"
        ),
        {
            "input_message_id": trace["input_message_id"],
            "output_message_id": trace["output_message_id"],
        },
    )
    return {
        "trace": trace,
        "spans": [dict(row._mapping) for row in spans_result],
        "scores": [dict(row._mapping) for row in scores_result],
        "messages": [dict(row._mapping) for row in messages_result],
    }
