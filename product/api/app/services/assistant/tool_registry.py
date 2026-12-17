"""Discover and execute endpoints explicitly marked with `@ai_tool`."""

import base64
import binascii
import json
import logging
import re
from collections.abc import Callable
from typing import Any, Literal

import httpx
from fastapi import APIRouter, FastAPI

from app.core.context import current_request_headers
from app.services.assistant.ai_tool import AI_TOOL_ATTR


logger = logging.getLogger("uvicorn.error")
from app.services.accounting.router import router as accounting_router
from app.services.agents.router import router as agents_router
from app.services.data.router import router as data_router
from app.services.forecasting.router import router as forecasting_router
from app.services.inventory.router import router as inventory_router
from app.services.llm.decision.router import router as llm_decision_router
from app.services.llm.kernel.router import router as llm_kernel_router
from app.services.menu.router import router as menu_router
from app.services.system.router import router as system_router
from app.services.system.router import health_router
from app.services.timesheet.router import router as timesheet_router
from app.services.traces.router import router as traces_router


REGISTERED_ROUTERS: list[APIRouter] = [
    accounting_router,
    agents_router,
    data_router,
    forecasting_router,
    inventory_router,
    menu_router,
    timesheet_router,
    system_router,
    health_router,
    traces_router,
    llm_kernel_router,
    llm_decision_router,
]

ChatPageId = Literal[
    "all",
    "agents",
    "home",
    "inventory.stock",
    "inventory.checklist",
    "inventory.equipment",
    "accounting",
    "menu.items",
    "menu.cost",
    "forecasting.reports",
    "timesheet.clock",
    "timesheet.schedule",
    "data.db",
    "data.traces",
    "data.uptime",
    "data.engine",
]

PAGE_ID_TOOL_TAGS: dict[ChatPageId, set[str] | None] = {
    "all": None,
    "home": None,
    "agents": {"agents", "llm-kernel", "llm-decision"},
    "inventory.stock": {"inventory"},
    "inventory.checklist": {"inventory"},
    "inventory.equipment": {"inventory"},
    "accounting": {"accounting"},
    "menu.items": {"menu"},
    "menu.cost": {"menu"},
    "forecasting.reports": {"forecasting"},
    "timesheet.clock": {"timesheet"},
    "timesheet.schedule": {"timesheet"},
    "data.db": {"data"},
    "data.traces": {"data", "traces"},
    "data.uptime": {"data", "system"},
    "data.engine": {"data", "llm-kernel", "llm-decision"},
}

def _router_endpoints(router: APIRouter) -> set[Callable[..., object]]:
    return {
        route.endpoint
        for route in router.routes
        if getattr(route, "endpoint", None) is not None
        and getattr(route.endpoint, AI_TOOL_ATTR, None) is not None
    }


def register_router(router: APIRouter) -> None:
    REGISTERED_ROUTERS.append(router)
    ENABLED_AI_TOOLS.update(_router_endpoints(router))


ENABLED_AI_TOOLS: set[Callable[..., object]] = {
    endpoint
    for router in REGISTERED_ROUTERS
    for endpoint in _router_endpoints(router)
}


def _function_name(name: str, method: str, path: str) -> str:
    value = name or f"{method}_{path}"
    value = re.sub(r"[^a-zA-Z0-9_]+", "_", value).strip("_")
    return value[:64] or "restaurant_service"


def _dereference(schema: dict[str, Any], openapi: dict[str, Any]) -> dict[str, Any]:
    for _ in range(20):
        if "$ref" not in schema:
            return schema

        node: Any = openapi
        for part in schema["$ref"].removeprefix("#/").split("/"):
            node = node.get(part, {})
        schema = node

    return schema


def _parameters(operation: dict[str, Any], openapi: dict[str, Any]) -> dict[str, Any]:
    properties: dict[str, Any] = {}
    required: list[str] = []

    for parameter in operation.get("parameters", []):
        name = parameter.get("name")
        if not name or parameter.get("in") not in {"path", "query"}:
            continue

        schema = dict(parameter.get("schema") or {})
        if parameter.get("description"):
            schema["description"] = parameter["description"]
        properties[name] = schema
        if parameter.get("required"):
            required.append(name)

    body_schema_ref = (
        operation.get("requestBody", {})
        .get("content", {})
        .get("application/json", {})
        .get("schema")
    )
    if body_schema_ref:
        body_schema = _dereference(body_schema_ref, openapi)
        properties["body"] = {
            "type": "object",
            "description": "Request body",
            **body_schema,
        }
        if operation.get("requestBody", {}).get("required"):
            required.append("body")

    multipart_schema_ref = (
        operation.get("requestBody", {})
        .get("content", {})
        .get("multipart/form-data", {})
        .get("schema")
    )
    if multipart_schema_ref:
        multipart_schema = _dereference(multipart_schema_ref, openapi)
        required_fields = set(multipart_schema.get("required", []))
        for name in multipart_schema.get("properties", {}):
            properties[name] = {
                "type": "array",
                "items": {"type": "string"},
                "description": "Base64 data URLs, for example data:image/jpeg;base64,...",
            }
            if name in required_fields:
                required.append(name)

    return {"type": "object", "properties": properties, "required": required}


def _candidate_routes(app: FastAPI):
    # Force FastAPI to materialize routes from included routers.
    openapi = app.openapi()
    for route in app.routes:
        yield from [route, *getattr(route, "_effective_candidates", [])]
    return openapi


def build_tools(
    app: FastAPI,
    *,
    page_id: ChatPageId | None = None,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Build tools from explicitly enabled endpoints marked with `@ai_tool`."""
    openapi = app.openapi()
    definitions: list[dict[str, Any]] = []
    registry: dict[str, dict[str, Any]] = {}
    allowed_tags = PAGE_ID_TOOL_TAGS.get(page_id or "all")

    for route in app.routes:
        effective_route_contexts = getattr(route, "effective_route_contexts", None)
        candidates = (
            list(effective_route_contexts())
            if effective_route_contexts
            else [route]
        )

        for candidate in candidates:
            endpoint = getattr(candidate, "endpoint", None)
            metadata = getattr(endpoint, AI_TOOL_ATTR, None)
            if not metadata:
                continue
            if endpoint not in ENABLED_AI_TOOLS:
                continue
            if allowed_tags is not None and not allowed_tags.intersection(candidate.tags or set()):
                continue

            path = candidate.path
            methods = set(getattr(candidate, "methods", set())) - {"HEAD"}
            base_name = metadata.get("name") or endpoint.__name__

            for method in sorted(methods):
                method_key = method.lower()
                operation = openapi.get("paths", {}).get(path, {}).get(method_key, {})
                tool_name = base_name
                if len(methods) > 1:
                    tool_name = f"{base_name}_{method_key}"

                name = _function_name(tool_name, method, path)
                if name in registry:
                    raise RuntimeError(f"Duplicate AI tool name: {name}")

                summary = operation.get("summary") or operation.get("description", "").splitlines()[0]
                description = metadata.get("description") or operation.get("description") or summary
                description = f"{description} Endpoint: {method.upper()} {path}."

                definition = {
                    "type": "function",
                    "name": name,
                    "description": description,
                    "parameters": _parameters(operation, openapi),
                }
                definitions.append(definition)
                registry[name] = {
                    "path": path,
                    "method": method,
                    "definition": definition,
                    "multipart": "multipart/form-data"
                    in operation.get("requestBody", {}).get("content", {}),
                }

    return definitions, registry


async def execute_tool(
    app: FastAPI,
    tool_name: str,
    registry: dict[str, dict[str, Any]],
    arguments: dict[str, Any],
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    spec = registry.get(tool_name)
    if spec is None:
        raise ValueError(f"Unknown AI tool: {tool_name}")

    required_parameters = spec["definition"]["parameters"].get("required", [])
    missing_parameters = [
        parameter_name
        for parameter_name in required_parameters
        if parameter_name not in arguments or arguments[parameter_name] is None
    ]
    if missing_parameters:
        names = ", ".join(missing_parameters)
        raise ValueError(f"Missing required parameters: {names}")

    path = spec["path"]
    method = spec.get("method", "GET")
    allowed_parameters = spec["definition"]["parameters"].get("properties", {})
    query: dict[str, Any] = {}

    for match in re.findall(r"{([^}]+)}", path):
        if match not in arguments:
            raise ValueError(f"Missing path argument: {match}")
        path = path.replace(f"{{{match}}}", str(arguments[match]), 1)

    for name, value in arguments.items():
        if name == "body" or name not in allowed_parameters or value is None:
            continue
        query[name] = value

    files: list[tuple[str, tuple[str, bytes, str]]] | None = None
    if spec["multipart"]:
        encoded_files = arguments.get("files")
        if not isinstance(encoded_files, list) or not encoded_files:
            raise ValueError("files must contain at least one base64 data URL")

        files = []
        for encoded_file in encoded_files:
            match = re.fullmatch(
                r"data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=\s]+)",
                encoded_file,
            )
            if not match:
                raise ValueError("Files must be base64 data URLs for JPEG, PNG, or WebP")

            content_type = match.group(1)
            try:
                content = base64.b64decode(match.group(2), validate=True)
            except (ValueError, binascii.Error) as exc:
                raise ValueError("File contains invalid base64 data") from exc
            files.append(
                ("files", ("image", content, content_type))
            )

    transport = httpx.ASGITransport(app=app)
    forward_headers = headers if headers is not None else current_request_headers()
    async with httpx.AsyncClient(transport=transport, base_url="http://assistant") as client:
        if files:
            response = await client.request(
                method, path, params=query, files=files, headers=forward_headers
            )
        else:
            response = await client.request(
                method,
                path,
                params=query,
                json=arguments.get("body"),
                headers=forward_headers,
            )
        request_query = re.sub(r"^https?://[^/]+", "", str(response.request.url))
        logger.info(
            "AI tool endpoint: tool=%s method=%s target=%s status=%s",
            tool_name,
            method.upper(),
            request_query,
            response.status_code,
        )
        try:
            payload = response.json()
        except ValueError:
            payload = {"text": response.text}

        return {
            "status": response.status_code,
            "content": payload if response.is_success else {"error": payload},
        }


def tool_result_context(message: str, tool_name: str, result: dict[str, Any]) -> str:
    return (
        "Answer the user's restaurant question using the service result. "
        "Respond like a knowledgeable restaurant coworker. "
        "Be brief and conversational. Lead with the answer in one short sentence. "
        "Add a short list only when it directly supports the answer. "
        "Use concrete numbers and never invent data.\n\n"
        f"User question: {message}\n"
        f"Tool used: {tool_name}\n"
        f"Tool result:\n{json.dumps(result, default=str)}"
    )
