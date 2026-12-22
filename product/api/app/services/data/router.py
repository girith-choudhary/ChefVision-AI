"""Read-only database and operational data APIs for the Data tab."""

from datetime import date, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_request_context
from app.core.context import RequestContext
from app.core.db import get_session
from app.services.assistant.ai_tool import ai_tool
from app.services.data import db, engine, traces, uptime
from app.services.data.schemas import LaborEventIn, OrderIn, SalesIn

router = APIRouter(tags=["data"])


@router.get("/tables")
@ai_tool(description="List database tables with columns and row counts", name="get_database_tables")
async def get_database_tables(session: AsyncSession = Depends(get_session)):
    return await db.list_tables(session)


@router.get("/db/tables")
@ai_tool(description="List database tables with searchable names and metadata", name="search_database_tables")
async def search_database_tables(
    search: str | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await db.list_tables(session, search=search)


@router.get("/tables/{table_name}/columns")
@ai_tool(description="Read columns for a database table", name="get_database_table_columns")
async def get_database_table_columns(
    table_name: str,
    session: AsyncSession = Depends(get_session),
):
    return await db.table_columns(session, table_name)


@router.get("/tables/{table_name}/rows")
@ai_tool(description="Read rows from a database table with pagination", name="get_database_table_rows")
async def get_database_table_rows(
    table_name: str,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    order_by: str | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await db.list_rows(
        session, table_name, limit=limit, offset=offset, order_by=order_by
    )


class ChatAccessIn(BaseModel):
    channel: str
    message: str


@router.get("/traces")
@ai_tool(description="Read recent AI traces with filters and pagination", name="list_ai_traces")
async def list_ai_traces(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    status: str | None = None,
    conversation_id: UUID | None = None,
    environment: str | None = None,
    started_after: datetime | None = None,
    started_before: datetime | None = None,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return await traces.list_traces(
        session,
        restaurant_id=context.restaurant_id,
        limit=limit,
        offset=offset,
        status=status,
        conversation_id=conversation_id,
        environment=environment,
        started_after=started_after,
        started_before=started_before,
    )


@router.get("/traces/{trace_id}")
@ai_tool(description="Read one AI trace with spans, scores, and messages", name="get_ai_trace")
async def get_ai_trace(
    trace_id: UUID,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return await traces.get_trace(session, trace_id, restaurant_id=context.restaurant_id)


@router.get("/uptime/summary")
@ai_tool(description="Read observed AI uptime and latency for a recent window", name="get_uptime_summary")
async def get_uptime_summary(
    window_hours: int = Query(default=24, ge=1, le=720),
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return await uptime.uptime_summary(
        session, restaurant_id=context.restaurant_id, window_hours=window_hours
    )


@router.get("/uptime/history")
@ai_tool(description="Read hourly or daily AI uptime history", name="get_uptime_history")
async def get_uptime_history(
    window_hours: int = Query(default=24, ge=1, le=720),
    bucket: str = Query(default="hour", pattern="^(hour|day)$"),
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return await uptime.uptime_history(
        session,
        restaurant_id=context.restaurant_id,
        window_hours=window_hours,
        bucket=bucket,
    )


@router.get("/uptime/incidents")
@ai_tool(description="Read recent failed AI operations", name="get_recent_incidents")
async def get_recent_incidents(
    limit: int = Query(default=25, ge=1, le=100),
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return await uptime.recent_incidents(
        session, restaurant_id=context.restaurant_id, limit=limit
    )


@router.get("/engine/connectors")
@ai_tool(description="List supported data engine connector capabilities", name="list_engine_connectors")
async def list_engine_connectors():
    return [
        {"key": "pos_read_only", "type": "pos", "mode": "read_only", "status": "available"},
        {"key": "pos_import", "type": "pos", "mode": "import", "status": "available"},
        {"key": "pmix_import", "type": "pmix", "mode": "import", "status": "available"},
        {"key": "labor_import", "type": "labor", "mode": "import", "status": "available"},
        {"key": "vendor_orders", "type": "vendor", "mode": "order", "status": "available"},
        {"key": "accounting_export", "type": "accounting", "mode": "export", "status": "available"},
        {"key": "chat_channels", "type": "ai_chat", "mode": "access", "status": "available"},
    ]


@router.get("/engine/pos/connections")
@ai_tool(description="List read-only POS connection access", name="list_pos_connections")
async def list_pos_connections():
    return [
        {
            "connector": "normalized_pos_read_only",
            "permissions": ["SELECT"],
            "inventory_improvement": "sales_usage_transactions",
            "status": "available",
        }
    ]


@router.post("/engine/imports/pos")
@ai_tool(description="Import a POS sales receipt and create inventory usage", name="import_pos_sales")
async def import_pos_sales(
    payload: SalesIn,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    result = await engine.import_sales(session, payload, kind="pos", restaurant_id=context.restaurant_id)
    await session.commit()
    return result


@router.post("/engine/imports/pmix")
@ai_tool(description="Import a PMIX sales record and create inventory usage", name="import_pmix")
async def import_pmix(
    payload: SalesIn,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    result = await engine.import_sales(session, payload, kind="pmix", restaurant_id=context.restaurant_id)
    await session.commit()
    return result


@router.post("/engine/imports/labor")
@ai_tool(description="Import a labor clock event from a supported system", name="import_labor")
async def import_labor(
    payload: LaborEventIn,
    session: AsyncSession = Depends(get_session),
):
    result = await engine.import_labor(session, payload)
    await session.commit()
    return result


@router.post("/engine/orders")
@ai_tool(description="Create an order through a supported vendor integration", name="create_vendor_order")
async def create_vendor_order(
    payload: OrderIn,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    result = await engine.create_vendor_order(session, payload, restaurant_id=context.restaurant_id)
    await session.commit()
    return result


@router.get("/engine/sales/daily")
@ai_tool(description="Read daily POS sales entries and totals", name="daily_sales_report")
async def daily_sales_report(
    business_date: date,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return await engine.daily_sales_report(
        session, restaurant_id=context.restaurant_id, business_date=business_date
    )


@router.post("/engine/accounting/invoices/{invoice_id}/transfer")
@ai_tool(description="Create an accounting-system transfer envelope for an invoice", name="transfer_invoice_to_accounting")
async def transfer_invoice_to_accounting(
    invoice_id: int,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return await engine.invoice_transfer(
        session, restaurant_id=context.restaurant_id, invoice_id=invoice_id
    )


@router.post("/engine/chat/access")
@ai_tool(description="Route a chat message through a supported integration channel", name="chat_access")
async def chat_access(payload: ChatAccessIn):
    supported = {"api", "chat", "messaging"}
    if payload.channel not in supported:
        raise HTTPException(422, "Unsupported chat channel")
    return {
        "channel": payload.channel,
        "accepted": True,
        "message_chars": len(payload.message),
        "target": "/assistant/chat",
    }
