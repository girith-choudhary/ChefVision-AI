import json
import logging
import re
from typing import Any

import httpx
from jsonschema import validate as validate_json

from app.core.config import settings
from app.services.agents.schemas import (
    AgentSpec,
    ConditionStep,
    EmitEventStep,
    ForeachStep,
    LlmPromptStep,
    NotifyStep,
    OutputStep,
    ToolCallStep,
    TransformStep,
)

logger = logging.getLogger(__name__)
Path = re.compile(r"^\$\.([A-Za-z0-9_.]+)$")


class AgentExecutionError(RuntimeError):
    pass


def _lookup(path: str, context: dict[str, Any]) -> Any:
    value: Any = context
    for part in path.removeprefix("$.").split("."):
        if isinstance(value, dict):
            value = value.get(part)
        elif isinstance(value, list):
            value = value[int(part)]
        else:
            return None
    return value


def resolve(value: Any, context: dict[str, Any]) -> Any:
    if isinstance(value, str):
        direct = Path.fullmatch(value.strip())
        if direct:
            return _lookup(direct.group(1), context)
        return re.sub(
            r"\{\{\s*([A-Za-z0-9_.]+)\s*\}\}",
            lambda match: str(_lookup(match.group(1), context) or ""),
            value,
        )
    if isinstance(value, dict):
        return {key: resolve(item, context) for key, item in value.items()}
    if isinstance(value, list):
        return [resolve(item, context) for item in value]
    return value


def _compare(left: Any, operator: str, right: Any) -> bool:
    if operator == "==":
        return left == right
    if operator == "!=":
        return left != right
    if operator == ">":
        return left > right
    if operator == ">=":
        return left >= right
    if operator == "<":
        return left < right
    if operator == "<=":
        return left <= right
    if operator == "contains":
        return right in left
    if operator == "truthy":
        return bool(left)
    return False


async def _call_tool(tool_name: str, args: dict[str, Any]) -> Any:
    from app.main import app
    from app.services.assistant.tool_registry import build_tools, execute_tool

    _, registry = build_tools(app)
    if tool_name not in registry:
        raise AgentExecutionError(f"Unknown agent tool: {tool_name}")
    return await execute_tool(app, tool_name, registry, args)


async def _prompt_llm(step: LlmPromptStep, value: Any) -> dict[str, Any]:
    if not settings.subq_api_key:
        raise AgentExecutionError("LLM API key is not configured")

    payload = {
        "model": step.model or settings.subq_decision_model,
        "messages": [
            {"role": "system", "content": step.instructions},
            {"role": "user", "content": json.dumps(value, default=str)},
        ],
        "response_format": {"type": "json_object"},
    }
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            f"{settings.subq_base_url}/chat/completions",
            headers={"Authorization": f"Bearer {settings.subq_api_key}"},
            json=payload,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        if not isinstance(parsed, dict):
            raise AgentExecutionError("LLM response must be a JSON object")
        if step.output_schema:
            validate_json(parsed, step.output_schema)
        return parsed


async def execute_steps(
    spec: AgentSpec,
    steps: list[dict[str, Any]],
    context: dict[str, Any],
) -> Any:
    for raw_step in steps:
        output_key = raw_step.get("output_key")
        step_type = raw_step.get("type")

        if step_type == "tool.call":
            step = ToolCallStep.model_validate(raw_step)
            result = await _call_tool(step.tool, resolve(step.args, context))
            value = result.get("content")
        elif step_type == "llm.prompt":
            step = LlmPromptStep.model_validate(raw_step)
            input_value = resolve(step.input_path, context) if step.input_path else context
            value = await _prompt_llm(step, input_value)
        elif step_type == "transform":
            step = TransformStep.model_validate(raw_step)
            value = resolve(step.value, context)
        elif step_type == "notify":
            step = NotifyStep.model_validate(raw_step)
            value = {"message": resolve(step.message, context), "channel": step.channel}
            logger.info("Agent notification: %s", value["message"])
        elif step_type == "emit.event":
            from app.core.db import SessionLocal
            from app.services.agents import service

            step = EmitEventStep.model_validate(raw_step)
            payload = resolve(step.payload, context)
            async with SessionLocal() as session:
                await service.publish_event(
                    session,
                    step.event_type,
                    restaurant_id=context.get("restaurant_id"),
                    payload=payload,
                )
            value = payload
        elif step_type == "output":
            step = OutputStep.model_validate(raw_step)
            return resolve(step.value, context)
        elif step_type == "condition":
            step = ConditionStep.model_validate(raw_step)
            left = resolve(step.left, context)
            branch = step.then if _compare(left, step.operator, resolve(step.right, context)) else step.otherwise
            value = await execute_steps(spec, branch, context)
        elif step_type == "foreach":
            step = ForeachStep.model_validate(raw_step)
            items = resolve(step.items_path, context)
            if not isinstance(items, list):
                raise AgentExecutionError("foreach items_path must resolve to a list")
            results = []
            for item in items[: step.max_items]:
                item_context = {**context, step.item_name: item}
                results.append(await execute_steps(spec, step.steps, item_context))
            value = results
        else:
            raise AgentExecutionError(f"Unknown agent step type: {step_type}")

        if output_key:
            context["steps"][output_key] = value
        context["last"] = value

    return context.get("last")


async def execute_spec(
    spec: AgentSpec,
    run_id: str,
    restaurant_id: int | None,
    payload: dict[str, Any],
) -> dict[str, Any]:
    context: dict[str, Any] = {
        "input": payload,
        "restaurant_id": restaurant_id,
        "run_id": run_id,
        "steps": {},
        "last": None,
    }
    if spec.input_schema:
        validate_json(payload, spec.input_schema)

    result = await execute_steps(
        spec,
        [step.model_dump(mode="json") for step in spec.steps],
        context,
    )
    if spec.output_schema:
        validate_json(result or {}, spec.output_schema)
    return result or {}
