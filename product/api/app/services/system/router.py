"""Generated platform catalog backing the Uptime endpoint view."""

import time
from datetime import datetime, timezone
from math import floor

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.config import settings
from app.services.assistant.ai_tool import ai_tool

router = APIRouter(tags=["system"])
health_router = APIRouter(tags=["system"])


def _schema_names(schema: dict) -> list[str]:
    ref = schema.get("$ref", "")
    if ref.startswith("#/components/schemas/"):
        return [ref.rsplit("/", 1)[-1]]

    if schema.get("type") == "array":
        return _schema_names(schema.get("items", {}))

    names = []
    for choice in schema.get("anyOf", []):
        names.extend(_schema_names(choice))
    return names


def _dereference(schema: dict, openapi: dict, depth: int = 0) -> dict:
    if depth > 5:
        return {}
    ref = schema.get("$ref")
    if ref and ref.startswith("#/components/schemas/"):
        name = ref.rsplit("/", 1)[-1]
        return openapi.get("components", {}).get("schemas", {}).get(name, {})
    return schema


def _body_inputs(schema: dict, openapi: dict) -> list[dict]:
    resolved = _dereference(schema, openapi)
    if resolved.get("type") == "array":
        resolved = _dereference(resolved.get("items", {}), openapi)
    if resolved.get("type") != "object" or not resolved.get("properties"):
        return []

    required = set(resolved.get("required", []))
    return [
        {
            "name": name,
            "in": "body",
            "required": name in required,
            "description": definition.get("description", ""),
            "schema": definition,
        }
        for name, definition in resolved.get("properties", {}).items()
    ]


def _crud(method: str) -> str:
    return {
        "get": "read",
        "post": "create",
        "put": "update",
        "patch": "update",
        "delete": "delete",
    }.get(method, method)


@health_router.get("/health")
@ai_tool(description="Check API service health", name="health")
async def health():
    return {"status": "ok", "service": settings.app_name}


@router.get("/endpoints")
@ai_tool(description="List system endpoint metadata and database tables", name="get_system_endpoints")
async def get_system_endpoints(request: Request):
    openapi = request.app.openapi()
    endpoints = []

    for path, methods in openapi.get("paths", {}).items():
        for method, operation in methods.items():
            if method not in {"get", "post", "put", "patch", "delete"}:
                continue

            request_schema = []
            request_body = operation.get("requestBody", {}).get("content", {})
            for content_type in ("application/json", "multipart/form-data"):
                schema = request_body.get(content_type, {}).get("schema")
                if schema:
                    request_schema = _schema_names(schema)
                    break

            response_schemas = []
            status_codes = []
            successful_status = None
            for status_code, response in operation.get("responses", {}).items():
                status_codes.append(int(status_code))
                if successful_status is None and status_code.startswith("2"):
                    successful_status = status_code

            if successful_status:
                response = operation.get("responses", {}).get(successful_status, {})
                for content_type in ("application/json", "text/event-stream"):
                    schema = response.get("content", {}).get(content_type, {}).get("schema")
                    if schema:
                        response_schemas.extend(_schema_names(schema))
                        break

            body_schema = None
            for content_type in ("application/json", "multipart/form-data"):
                body_schema = request_body.get(content_type, {}).get("schema")
                if body_schema:
                    break

            db_tables = operation.get("x-db-tables", [])
            mcp = operation.get("x-mcp", {"exposed": False})

            endpoints.append({
                "id": operation.get("operationId") or f"{method}:{path}",
                "method": method.upper(),
                "path": path,
                "summary": operation.get("summary") or operation.get("description", "").splitlines()[0],
                "description": operation.get("description", ""),
                "group": next(iter(operation.get("tags", ["General"])), "General"),
                "crud": _crud(method),
                "deprecated": operation.get("deprecated", False),
                "parameters": [
                    *operation.get("parameters", []),
                    *(_body_inputs(body_schema, openapi) if body_schema else []),
                ],
                "request_schema": request_schema,
                "response_schema": sorted(set(response_schemas)),
                "status_codes": sorted(status_codes),
                "db_tables": db_tables,
                "mcp": mcp,
                "openapi_url": f"{str(request.base_url).rstrip('/')}/openapi.json",
            })

    endpoints.sort(key=lambda item: (item["group"], item["path"], item["method"]))
    tables = sorted({table for endpoint in endpoints for table in endpoint["db_tables"]})

    return {
        "generated_at": time.time(),
        "openapi_version": openapi.get("openapi", "3.1.0"),
        "total_endpoints": len(endpoints),
        "endpoints": endpoints,
        "tables": tables,
    }


@router.get("/db-status")
@ai_tool(description="Check database connectivity, latency, and status", name="get_system_database_status")
async def get_system_database_status(session: AsyncSession = Depends(get_session)):
    started = time.perf_counter()
    try:
        await session.execute(text("SELECT 1"))
    except Exception as exc:
        latency_ms = floor((time.perf_counter() - started) * 1000)
        return {
            "status": "disconnected",
            "latency_ms": latency_ms,
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "error": str(exc) or exc.__class__.__name__,
        }

    return {
        "status": "connected",
        "latency_ms": floor((time.perf_counter() - started) * 1000),
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
