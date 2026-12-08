import json
import logging
import re
from decimal import Decimal
from numbers import Real
from typing import Any

import httpx

from app.core.config import settings
from app.services.traces.service import ChatTraceContext
from app.services.traces import service as trace_service


logger = logging.getLogger("uvicorn.error")

VISUAL_CAPABILITIES: dict[str, str] = {
    "area_chart": "Trends or cumulative values across an ordered period or category.",
    "bar_chart": "Comparing quantities, costs, sales, or gaps across items or days.",
    "box_plot": "Distributions, ranges, and outliers.",
    "candlestick": "Open/high/low/close style ranges.",
    "choropleth": "Geographic values by region or map area.",
    "composed_chart": "Multiple related measures with mixed bars and lines.",
    "funnel_chart": "Sequential stages with shrinking counts or conversion.",
    "gantt_chart": "Tasks, schedules, work orders, or maintenance timelines.",
    "gauge": "A single value against a target, limit, or capacity.",
    "heatmap": "Intensity or density across two categorical or time dimensions.",
    "line_chart": "Trends or connected changes across ordered periods.",
    "live_line_chart": "Continuously updating time-series values.",
    "particle_line": "Animated flow or motion along a line trend.",
    "pie_chart": "Part-to-whole shares when there are few categories.",
    "profit_loss_line": "Positive and negative financial movement over time.",
    "radar_chart": "Multi-factor profile or balanced scorecard.",
    "radial_chart": "Radial progress or compact circular comparison.",
    "ring_chart": "Progress toward targets or compact circular comparisons.",
    "sankey_chart": "Flow between sources and destinations.",
    "scatter_chart": "Relationship or correlation between two measures.",
    "sparkline": "A compact inline trend.",
    "sunburst_chart": "Hierarchical part-to-whole values.",
    "waterfall_chart": "Additions and subtractions from a starting value.",
    "metric": "One or a few headline values.",
    "list": "Short ordered or status-based records.",
    "table": "Detailed records where exact values matter.",
}


def _rows(content: Any) -> list[dict[str, Any]]:
    if isinstance(content, list) and all(isinstance(row, dict) for row in content):
        return content
    if isinstance(content, dict):
        for value in content.values():
            if isinstance(value, list) and all(isinstance(row, dict) for row in value):
                return value
    return []


def _numeric(value: Any) -> bool:
    return isinstance(value, (Real, Decimal)) and not isinstance(value, bool)


async def _subq(state: str, questions: dict[str, Any]) -> dict[str, Any]:
    payload = {
        "model": settings.subq_decision_model,
        "state": state,
        "questions": questions,
    }
    async with httpx.AsyncClient(timeout=8) as client:
        response = await client.post(
            f"{settings.subq_base_url}/systemone",
            headers={
                "Authorization": f"Bearer {settings.subq_api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
        response.raise_for_status()
        return response.json()


def _choice(answer: Any) -> str:
    return answer.get("choice", "") if isinstance(answer, dict) else ""


def _winning_capability(answer: Any) -> str:
    if not isinstance(answer, dict):
        return ""

    probabilities = answer.get("probabilities")
    if isinstance(probabilities, dict) and probabilities:
        return max(probabilities, key=probabilities.get)
    return _choice(answer)


def _meta_text(response_json: dict[str, Any]) -> str:
    output = response_json.get("output", [])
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

    if isinstance(response_json.get("content"), str):
        return response_json["content"]
    return ""


async def _meta_generate_ui(
    message: str,
    capability: str,
    tool_results: list[tuple[str, dict[str, Any]]],
) -> dict[str, Any] | None:
    from app.services.assistant.tools import DEFAULT_PROVIDER

    if not DEFAULT_PROVIDER.api_key:
        return None

    payload = {
        "model": DEFAULT_PROVIDER.model,
        "input": [
            {
                "role": "system",
                "content": (
                    "You generate ChefVision assistant UI. Return strict JSON only—no Markdown, comments, or code fences.\n\n"
                    f"The visual decision model selected this Bklit capability: {capability}.\n"
                    f"Capability meaning: {VISUAL_CAPABILITIES[capability]}\n\n"
                    "Generate exactly one trusted UINode object with this shape:\n"
                    '{"component":"Visual","title":string,"capability":"'
                    + capability
                    + '","data":object_array,"label_key":string,"value_key":string,"confidence":number}\n\n'
                    "Rules:\n"
                    "- Use only records and values from the supplied tool results.\n"
                    "- label_key and value_key must be exact keys present in every data row.\n"
                    "- value_key must be numeric in at least two rows.\n"
                    "- Use at most 12 rows in data, preserving meaningful order.\n"
                    "- Create a concise restaurant-operator title.\n"
                    "- Never invent, estimate, rename, or flatten values into strings.\n"
                    "- Never return executable code."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "user_question": message,
                        "selected_capability": capability,
                        "tool_results": [
                            {
                                "tool_name": tool_name,
                                "status": result.get("status"),
                                "content": result.get("content"),
                            }
                            for tool_name, result in tool_results
                            if result.get("status") == 200
                        ],
                    },
                    default=str,
                ),
            },
        ],
        "stream": False,
        "temperature": 0,
        "max_output_tokens": 4000,
        "top_p": 1,
        "reasoning": {"effort": "low"},
    }

    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            "https://api.meta.ai/v1/responses",
            headers={
                "Authorization": f"Bearer {DEFAULT_PROVIDER.api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
        response.raise_for_status()
        response_json = response.json()

    raw = _meta_text(response_json).strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE)
    try:
        node = json.loads(raw)
    except ValueError as exc:
        raise ValueError("Meta returned invalid visual UI JSON") from exc
    return node if isinstance(node, dict) else None


def _validate_visual_node(node: Any) -> dict[str, Any] | None:
    if not isinstance(node, dict) or node.get("component") != "Visual":
        return None

    capability = node.get("capability")
    data = node.get("data")
    label_key = node.get("label_key")
    value_key = node.get("value_key")
    if capability not in VISUAL_CAPABILITIES:
        return None
    if not isinstance(data, list) or not data or len(data) > 12:
        return None
    if not all(isinstance(row, dict) for row in data):
        return None
    if not isinstance(label_key, str) or any(label_key not in row for row in data):
        return None

    numeric_count = sum(
        _numeric(row.get(value_key))
        for row in data
        if isinstance(value_key, str)
    )
    if capability not in {"table", "list", "metric"}:
        if not isinstance(value_key, str) or numeric_count < 2:
            return None

    confidence = node.get("confidence", 0)
    if not _numeric(confidence):
        confidence = 0

    return {
        "component": "Visual",
        "title": str(node.get("title") or "Restaurant data"),
        "capability": capability,
        "data": data[:12],
        "label_key": label_key,
        "value_key": value_key or "",
        "confidence": float(confidence),
    }


async def build_visual_ui(
    message: str,
    final_output: str,
    tool_results: list[tuple[str, dict[str, Any]]],
    session: Any | None = None,
    trace_context: ChatTraceContext | None = None,
) -> dict[str, Any] | None:
    if not settings.subq_api_key or not final_output:
        return None

    decision_state = json.dumps(
        {
            "user_question": message,
            "assistant_final_output": final_output,
        },
        default=str,
    )
    decision_prompt = (
        "Decide whether the user question and assistant final output warrant a visual restaurant UI."
    )
    decision_span = await trace_service.start_llm_span(
        session,
        trace_context,
        name="SubQ visual decision",
        message=decision_prompt,
        model=settings.subq_decision_model,
        provider="subq",
    )

    try:
        decision = await _subq(
            (
                f"{decision_prompt}\n\nDecision input: {decision_state}"
            ),
            {
                "visual": {
                    "type": "noul",
                    "instructions": "Would a chart or visual component materially improve comprehension of this restaurant result?",
                    "criteria": {
                        "true": "The result has at least two structured business records with comparable values, daily metrics, trends, targets, distributions, rankings, or part-to-whole relationships; even a small two-point sales or labor comparison benefits from a chart",
                        "false": "The result is only a greeting, a single scalar, unsupported data, narrative-only context, or sensitive detail that should not be visualized",
                    },
                },
            },
        )
        visual_answer = decision.get("answers", {}).get("visual", {})
        await trace_service.finish_llm_span(
            session,
            decision_span,
            output_text=json.dumps(decision),
            usage=decision.get("usage"),
        )
        logger.info(
            "Visual UI decision: noul=%s answer=%s",
            visual_answer.get("noul"),
            visual_answer,
        )
        if float(visual_answer.get("noul", 0)) < 0.5:
            return None

        capability_selection = await _subq(
            f"Choose the best visual representation. Question and assistant reply: {decision_state}",
            {
                "component": {
                    "type": "choice",
                    "instructions": "Rank and choose the visual capability with the highest probability of communicating the result.",
                    "criteria": VISUAL_CAPABILITIES,
                },
            },
        )

        component_answer = capability_selection.get("answers", {}).get("component")
        capability = _winning_capability(component_answer)
        if capability not in VISUAL_CAPABILITIES:
            return None

        generated = await _meta_generate_ui(message, capability, tool_results)
        validated = _validate_visual_node(generated)
        if not validated:
            return None

        component_confidence = (
            component_answer.get("probabilities", {}).get(capability, 0)
            if isinstance(component_answer, dict)
            else 0
        )
        return {**validated, "confidence": float(component_confidence)}
    except (httpx.RequestError, httpx.HTTPStatusError, ValueError, TypeError, KeyError) as exc:
        if decision_span:
            await trace_service.fail_llm_span(session, decision_span, error=exc)
        logger.warning("Visual UI decision failed: %s", exc)
        return None
