import json
import time
import traceback
from uuid import UUID
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.assistant.client import (
    DEFAULT_PROVIDER,
    MetaProvider,
    meta_llm,
    stream_meta_llm,
)
from app.services.traces.models import AIConversation, AIMessage
from app.services.traces import service as trace_service
from app.services.traces.service import ChatTraceContext, SpanContext
from app.services.assistant.tool_registry import (
    ChatPageId,
    build_tools,
    execute_tool,
    tool_result_context,
)
from app.services.assistant.visual_ui import build_visual_ui

async def run_chat(
    message: str,
    provider: MetaProvider = DEFAULT_PROVIDER,
    *,
    session: AsyncSession | None = None,
    trace_context: ChatTraceContext | None = None,
):
    """Single provider-agnostic upstream.

    Yields normalized events so downstreams don't care about wire format:
      ("delta", "<text chunk>") — append to the reply
      ("final", "<full text>")  — authoritative text (emitted once at the end)
    """
    parts: list[str] = []
    final_text: str | None = None
    span_context: SpanContext | None = await trace_service.start_llm_span(
        session,
        trace_context,
        name="AskCarmel LLM",
        message=message,
        model=provider.model,
        provider=provider.name,
    )
    first_token_ms: int | None = None
    usage: dict | None = None
    started_at = time.perf_counter()

    try:
        async for event in stream_meta_llm(
            message,
            provider=provider,
            temperature=1,
        ):
            if event.kind == "delta":
                if first_token_ms is None:
                    first_token_ms = int((time.perf_counter() - started_at) * 1000)
                parts.append(event.text)
                yield ("delta", event.text)
            elif event.kind == "final":
                final_text = event.text
                usage = event.usage

        reply = (final_text or "".join(parts)).strip() or "Empty response."
        await trace_service.finish_llm_span(
            session,
            span_context,
            output_text=reply,
            first_token_ms=first_token_ms,
            usage=usage,
        )
        yield ("final", reply)
    except BaseException as exc:
        await trace_service.fail_llm_span(session, span_context, error=exc)
        raise


async def infer_session_title(
    session: AsyncSession,
    conversation_id: UUID,
    *,
    restaurant_id: int,
    provider: MetaProvider = DEFAULT_PROVIDER,
) -> str | None:
    conversation = await session.get(AIConversation, conversation_id)
    if conversation is None or conversation.restaurant_id != restaurant_id:
        return None

    message_filters = [AIMessage.conversation_id == conversation_id]
    input_message = (await session.scalars(
        select(AIMessage)
        .where(*message_filters, AIMessage.role == "user")
        .order_by(AIMessage.created_at.asc())
        .limit(1)
    )).first()
    output_message = (await session.scalars(
        select(AIMessage)
        .where(*message_filters, AIMessage.role == "assistant")
        .order_by(AIMessage.created_at.asc())
        .limit(1)
    )).first()
    if input_message is None or output_message is None:
        return None

    naming_message = (
        f"Input: {input_message.content or ''}\n\n"
        f"Output: {(output_message.content or '')[:1200]}\n\n"
        "Create a specific session title of three to four words."
    )
    result = await meta_llm(
        naming_message,
        provider=provider,
        system=(
            "Create a concise three-to-four-word session title from the exchange. "
            "Return only the title. Do not use quotes or punctuation at the end."
        ),
        temperature=0,
        max_output_tokens=64,
        timeout=20,
    )
    title_lines = result.text.strip().splitlines()
    title = next((line.strip() for line in title_lines if line.strip()), "")
    title = " ".join(title.split()[:4])[:80].strip()

    if not title:
        return None

    conversation.title = title
    await session.commit()
    return title


async def select_tools(
    provider: MetaProvider,
    message: str,
    tools: list[dict[str, Any]],
    *,
    page_id: ChatPageId | None = None,
    session: AsyncSession | None = None,
    trace_context: ChatTraceContext | None = None,
) -> list[tuple[str, dict[str, Any]]]:
    """Ask the provider to choose the optional service tools needed for the request."""
    if not tools:
        return []

    greeting = message.strip().lower()
    if greeting in {"hi", "hey", "hello", "yo", "howdy"} or greeting.rstrip("!.? ") in {
        "good morning",
        "good afternoon",
        "good evening",
    }:
        return []

    selection_message = (
        f"{message}\n\n"
        "Assess whether the registered tools are needed for this request. "
        "Call only tools required to answer or perform the action. "
        "If none are needed, return no tool calls."
    )
    result = await meta_llm(
        selection_message,
        provider=provider,
        tools=tools,
        system=(
            "You are a restaurant operator or manager answering as AskCarmel. "
            "The provided tools are available, but optional. Use a tool only when the request "
            "needs live restaurant data or an action. Greetings and general conversation need no tool. "
            f"The current workspace page is {page_id or 'all'} and limits which tools are available. "
            "Use only the provided tools. When a request clearly needs data or an action, call every "
            "relevant provided tool needed to answer it. "
            "If different areas are needed, call each tool once. "
            "Use current-year and current-week dates for unspecified ranges. "
            "Never say you lack live access and never ask the user whether they mean restaurant operations."
        ),
        temperature=0,
        max_output_tokens=4000,
        timeout=45,
    )

    tool_names = [tool.get("function", {}).get("name", tool.get("name", "")) for tool in tools]
    span = await trace_service.start_llm_span(
        session,
        trace_context,
        name="AskCarmel tool selection",
        message=message,
        model=provider.model,
        provider=provider.name,
    )
    try:
        event = result.response
        provider_output = event.get("response", {}).get("output") or event.get("output") or []
        selected_tools: list[tuple[str, dict[str, Any]]] = []
        for item in provider_output:
            if item.get("type") != "function_call":
                continue
            name = item.get("name")
            raw_arguments = item.get("arguments") or "{}"
            try:
                arguments = json.loads(raw_arguments)
            except (TypeError, ValueError):
                arguments = {}
            if name and isinstance(arguments, dict):
                selected_tools.append((name, arguments))

        await trace_service.finish_llm_span(
            session,
            span,
            output_text=json.dumps(
                [{"tool": name, "arguments": args} for name, args in selected_tools],
                default=str,
            ),
            usage=event.get("response", {}).get("usage") or event.get("usage"),
        )
        return selected_tools
    except BaseException as exc:
        await trace_service.fail_llm_span(session, span, error=exc)
        raise


async def chat(
    message: str,
    session: AsyncSession | None = None,
    provider: MetaProvider = DEFAULT_PROVIDER,
) -> dict:
    """Downstream 1 — regular (non-SSE): collect the upstream into one JSON reply."""
    reply = "Empty response."
    trace_context = await trace_service.start_chat_turn(session, message)
    try:
        async for kind, text in run_chat(
            message,
            provider,
            session=session,
            trace_context=trace_context,
        ):
            if kind == "final":
                reply = text
        trace_id = await trace_service.finish_chat_turn(
            session,
            trace_context,
            reply=reply,
            render_ui=None,
        )
        return {
            "reply": reply,
            "render_ui": None,
            "trace_id": str(trace_id) if trace_id else None,
        }
    except Exception as exc:
        await trace_service.fail_chat_turn(session, trace_context, error=exc)
        raise


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"


def _step(id: str, label: str, status: str, detail: list[str] | None = None) -> str:
    return _sse({"step": {"id": id, "label": label, "status": status, "detail": detail or []}})


async def stream_chat(
    message: str,
    session: AsyncSession | None = None,
    provider: MetaProvider = DEFAULT_PROVIDER,
    app: Any = None,
    page_id: ChatPageId | None = None,
    conversation_id: UUID | None = None,
    headers: dict[str, str] | None = None,
):
    """Downstream 2 — SSE: wrap the same upstream in `data: {...}` events.

    Events sent to the browser:
      {"step": {"id": ..., "label": ..., "status": ..., "detail": [...]}} — progress
      {"delta": "<text chunk>"}                      — append to the reply
      {"done": true, "reply": "...", "render_ui": …} — final authoritative text
    Followed by `data: [DONE]`.
    """
    try:
        yield _step("working", "Working on it", "running")
        trace_context = await trace_service.start_chat_turn(
            session,
            message,
            channel="chat",
            conversation_id=conversation_id,
        )
        reply = "Empty response."
        prompt = message
        sources: list[dict[str, str]] = []
        tool_results: list[tuple[str, dict[str, Any]]] = []
        tool_call_id_base = f"tool_{time.time_ns()}"

        if app is not None:
            definitions, registry = build_tools(app, page_id=page_id)
            selected_tools = await select_tools(
                provider,
                message,
                definitions,
                page_id=page_id,
                session=session,
                trace_context=trace_context,
            )
            prompt_sections: list[str] = []
            tool_results: list[tuple[str, dict[str, Any]]] = []

            for index, (tool_name, arguments) in enumerate(selected_tools):
                tool_call_id = f"{tool_call_id_base}_{index}"
                tool_names = [name for name, _ in selected_tools]
                yield _step("service", "Checking restaurant services", "running", tool_names)
                yield _sse({
                    "tool_call": {
                        "id": tool_call_id,
                        "tool": tool_name,
                        "arguments": arguments,
                    },
                })
                tool_span = await trace_service.start_llm_span(
                    session,
                    trace_context,
                    name=f"tool: {tool_name}",
                    message=json.dumps(arguments),
                    model="restaurant-service",
                    provider="chefvision",
                )
                try:
                    result = await execute_tool(app, tool_name, registry, arguments, headers=headers)
                    await trace_service.finish_llm_span(
                        session,
                        tool_span,
                        output_text=json.dumps(result, default=str),
                    )
                    prompt_sections.append(tool_result_context(message, tool_name, result))
                    tool_results.append((tool_name, result))
                    tool_sources = [{
                        "id": f"{tool_name}_{tool_call_id}",
                        "domain": "ChefVision API",
                        "title": tool_name,
                        "quote": json.dumps(result.get("content"), default=str)[:240],
                    }]
                    sources.extend(tool_sources)
                    yield _sse({
                        "tool_result": {
                            "id": tool_call_id,
                            "state": "output-available",
                            "result": f"{len(result.get('content', []))} rows"
                                if isinstance(result.get("content"), list)
                                else "Complete",
                            "sources": tool_sources,
                        },
                    })
                    yield _step("service", "Checking restaurant services", "done", tool_names)
                except Exception as exc:
                    await trace_service.fail_llm_span(session, tool_span, error=exc)
                    yield _sse({
                        "tool_result": {
                            "id": tool_call_id,
                            "state": "output-error",
                            "error": str(exc),
                        },
                    })
                    yield _step("service", "Checking restaurant services", "error", tool_names)
                    raise

            if prompt_sections:
                prompt = "\n\n".join(prompt_sections)

        async for kind, text in run_chat(
            prompt,
            provider,
            session=session,
            trace_context=trace_context,
        ):
            if kind == "delta":
                yield _sse({"delta": text})
            elif kind == "final":
                reply = text
        yield _step("working", "Working on it", "done")
        yield _sse({"visual_ui_generating": True})
        render_ui = await build_visual_ui(
            message,
            reply,
            tool_results,
            session,
            trace_context,
        )
        trace_id = await trace_service.finish_chat_turn(
            session,
            trace_context,
            reply=reply,
            render_ui=render_ui,
        )
    except GeneratorExit as exc:
        await trace_service.fail_chat_turn(session, trace_context, error=exc)
        raise
    except Exception as exc:  # surface upstream failures as an SSE error event
        await trace_service.fail_chat_turn(session, trace_context, error=exc)
        yield _step("working", "Working on it", "error")
        yield _sse({
            "error": str(exc),
            **({"trace_id": str(trace_context.trace_id)} if trace_context else {}),
        })
        yield "data: [DONE]\n\n"
        return
    except BaseException as exc:
        await trace_service.fail_chat_turn(session, trace_context, error=exc)
        raise

    yield _sse({
        "done": True,
        "reply": reply,
        "render_ui": render_ui,
            "sources": sources,
        "trace_id": str(trace_id) if trace_id else None,
        **({"conversation_id": str(trace_context.conversation_id)} if trace_context else {}),
    })
    yield "data: [DONE]\n\n"


