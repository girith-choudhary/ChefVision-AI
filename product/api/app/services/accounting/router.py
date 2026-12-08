import json
from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.restaurant_context import get_current_restaurant_id
from app.services.accounting import common, invoice_service, labor_service, purchase_service
from app.services.accounting.document_ingestion import ingest_accounting_document, ingest_accounting_document_stream
from app.services.accounting.schemas import (
    AccountingCategoryCreate,
    BillPaymentCreate,
    IntegrationCreate,
    InvoiceCreate,
    LaborImportCreate,
    PurchaseOrderCreate,
    SupplierCreate,
    SupplierUpdate,
    VendorMappingCreate,
)
from app.services.assistant.ai_tool import ai_tool

router = APIRouter(tags=["accounting"])


@router.get("/status")
@ai_tool(description="Check the accounting service status", name="get_accounting_status")
async def get_accounting_status():
    return {"service": "accounting", "status": "ready"}


@router.get("/suppliers")
@ai_tool(description="List vendors used by accounting", name="list_suppliers")
async def list_suppliers(active_only: bool = True, session: AsyncSession = Depends(get_session)):
    return await common.list_suppliers(session, active_only)


@router.post("/suppliers")
@ai_tool(description="Create a supplier or vendor", name="create_supplier")
async def create_supplier(payload: SupplierCreate, session: AsyncSession = Depends(get_session)):
    return common.scalar_dict(await common.create_supplier(session, payload), exclude=())


@router.patch("/suppliers/{supplier_id}")
@ai_tool(description="Update supplier or vendor details", name="update_supplier")
async def update_supplier(supplier_id: int, payload: SupplierUpdate, session: AsyncSession = Depends(get_session)):
    return common.scalar_dict(await common.update_supplier(session, supplier_id, payload), exclude=())


@router.get("/vendor-mappings")
@ai_tool(description="Map vendor products and SKUs to internal items", name="list_vendor_mappings")
async def list_vendor_mappings(
    restaurant_id: int,
    supplier_id: int | None = None,
    item_id: int | None = None,
    session: AsyncSession = Depends(get_session),
):
    return [common.scalar_dict(row, exclude=()) for row in await common.list_vendor_mappings(session, restaurant_id, supplier_id, item_id)]


@router.post("/vendor-mappings")
@ai_tool(description="Create a vendor product to ingredient mapping", name="create_vendor_mapping")
async def create_vendor_mapping(payload: VendorMappingCreate, session: AsyncSession = Depends(get_session)):
    return common.scalar_dict(await common.create_vendor_mapping(session, payload), exclude=())


@router.get("/accounting-categories")
@ai_tool(description="List accounting purchase categories", name="list_accounting_categories")
async def list_accounting_categories(restaurant_id: int, session: AsyncSession = Depends(get_session)):
    return [common.scalar_dict(row, exclude=()) for row in await common.list_accounting_categories(session, restaurant_id)]


@router.post("/accounting-categories")
@ai_tool(description="Create an accounting purchase category", name="create_accounting_category")
async def create_accounting_category(payload: AccountingCategoryCreate, session: AsyncSession = Depends(get_session)):
    return common.scalar_dict(await common.create_accounting_category(session, payload), exclude=())


@router.post("/invoices/extract")
@ai_tool(description="Extract structured invoice data from an uploaded document", name="extract_invoice")
async def extract_invoice(file: UploadFile = File(...)):
    return {"filename": file.filename, "content_type": file.content_type, **invoice_service.extract_invoice_data(await file.read())}


@router.post("/documents/upload")
@ai_tool(description="Classify and parse an uploaded accounting document into an invoice or purchase order", name="upload_accounting_document")
async def upload_accounting_document(
    file: UploadFile = File(...),
    restaurant_id: int = Depends(get_current_restaurant_id),
    session: AsyncSession = Depends(get_session),
):
    return await ingest_accounting_document(session, restaurant_id=restaurant_id, upload=file)


@router.post("/documents/upload/stream")
async def upload_accounting_document_stream(
    file: UploadFile = File(...),
    restaurant_id: int = Depends(get_current_restaurant_id),
    session: AsyncSession = Depends(get_session),
):
    """Streaming upload that emits SSE progress events for each pipeline step."""

    async def generate():
        async for event in ingest_accounting_document_stream(session, restaurant_id=restaurant_id, upload=file):
            yield f"data: {json.dumps(event, default=str)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.post("/invoices/upload")
@ai_tool(description="Upload an invoice photo, PDF, email capture, or integration document", name="upload_invoice")
async def upload_invoice(
    file: UploadFile = File(...),
    payload_json: str = Form(...),
    source_channel: str = Form("upload"),
    session: AsyncSession = Depends(get_session),
):
    try:
        payload = InvoiceCreate.model_validate(json.loads(payload_json))
    except (json.JSONDecodeError, ValidationError) as exc:
        raise HTTPException(422, "payload_json must contain a valid invoice") from exc
    return await invoice_service.upload_invoice(session, payload, file, source_channel)


@router.get("/invoices")
@ai_tool(description="List invoice history", name="list_invoices")
async def list_invoices(
    restaurant_id: int = Depends(get_current_restaurant_id),
    supplier_id: int | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await invoice_service.list_invoices(session, restaurant_id, supplier_id)


@router.post("/invoices")
@ai_tool(description="Create a posted supplier invoice with quantities, prices and tax", name="create_invoice")
async def create_invoice(payload: InvoiceCreate, session: AsyncSession = Depends(get_session)):
    return await invoice_service.create_invoice(session, payload)


@router.get("/invoices/{invoice_id}")
@ai_tool(description="Read invoice lines and payment state", name="get_invoice")
async def get_invoice(invoice_id: int, session: AsyncSession = Depends(get_session)):
    return await invoice_service.get_invoice_detail(session, invoice_id)


@router.get("/suppliers/{supplier_id}/invoice-history")
@ai_tool(description="Track invoice history by supplier", name="supplier_invoice_history")
async def supplier_invoice_history(supplier_id: int, restaurant_id: int, session: AsyncSession = Depends(get_session)):
    return await invoice_service.supplier_invoice_history(session, restaurant_id, supplier_id)


@router.get("/price-comparison")
@ai_tool(description="Compare prices across suppliers", name="price_comparison")
async def price_comparison(item_id: int | None = None, session: AsyncSession = Depends(get_session)):
    return await invoice_service.price_comparison(session, item_id)


@router.get("/price-increases")
@ai_tool(description="Identify unexpected purchase price increases", name="price_increases")
async def price_increases(threshold_pct: float = 10, session: AsyncSession = Depends(get_session)):
    return await invoice_service.unexpected_price_increases(session, threshold_pct)


@router.get("/items/{item_id}/price-history")
@ai_tool(description="Maintain and read product-level purchase price history", name="item_price_history")
async def item_price_history(item_id: int, session: AsyncSession = Depends(get_session)):
    return await invoice_service.item_price_history(session, item_id)


@router.post("/invoices/{invoice_id}/export")
@ai_tool(description="Transfer invoice data into a supported accounting system", name="export_invoice")
async def export_invoice(invoice_id: int, payload: IntegrationCreate, session: AsyncSession = Depends(get_session)):
    return await invoice_service.export_invoice(session, invoice_id, payload)


@router.get("/accounting-exports")
@ai_tool(description="Read accounting software integration exports", name="list_integrations")
async def list_integrations(invoice_id: int | None = None, session: AsyncSession = Depends(get_session)):
    return await invoice_service.list_integrations(session, invoice_id)


@router.get("/purchase-orders")
@ai_tool(description="List purchase orders and invoice receipt progress", name="list_purchase_orders")
async def list_purchase_orders(restaurant_id: int, session: AsyncSession = Depends(get_session)):
    return await purchase_service.list_purchase_orders(session, restaurant_id)


@router.post("/purchase-orders")
@ai_tool(description="Place an order through draft or vendor integration workflows", name="create_purchase_order")
async def create_purchase_order(payload: PurchaseOrderCreate, session: AsyncSession = Depends(get_session)):
    return await purchase_service.create_purchase_order(session, payload)


@router.get("/order-guide")
@ai_tool(description="Read a vendor order guide with par levels and on-hand stock", name="order_guide")
async def order_guide(
    restaurant_id: int = Depends(get_current_restaurant_id),
    supplier_id: int | None = None,
    category: str | None = None,
    storage_location: str | None = None,
    below_par_only: bool = False,
    session: AsyncSession = Depends(get_session),
):
    return await purchase_service.order_guide(session, restaurant_id, supplier_id, category, storage_location, below_par_only)


@router.get("/order-guide/shared")
@ai_tool(description="Aggregate ordering needs across outlets", name="shared_order_guide")
async def shared_order_guide(item_name: str | None = None, session: AsyncSession = Depends(get_session)):
    return await purchase_service.shared_order_guide(session, item_name)


@router.get("/purchase-history")
@ai_tool(description="Read vendor and product purchase history", name="purchase_history")
async def purchase_history(
    restaurant_id: int,
    supplier_id: int | None = None,
    item_id: int | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await purchase_service.vendor_product_history(session, restaurant_id, supplier_id, item_id)


@router.get("/purchases/analysis")
@ai_tool(description="Run inventory and purchasing analysis", name="purchase_analysis")
async def purchase_analysis(restaurant_id: int, session: AsyncSession = Depends(get_session)):
    return await purchase_service.purchase_analysis(session, restaurant_id)


@router.post("/purchase-orders/{order_id}/export")
@ai_tool(description="Transfer a purchase order to accounting or vendor software", name="export_purchase_order")
async def export_purchase_order(order_id: int, payload: IntegrationCreate, session: AsyncSession = Depends(get_session)):
    return await purchase_service.export_purchase_order(session, order_id, payload)


@router.post("/bill-payments")
@ai_tool(description="Schedule or record a partial bill payment", name="create_bill_payment")
async def create_bill_payment(payload: BillPaymentCreate, session: AsyncSession = Depends(get_session)):
    return await purchase_service.create_bill_payment(session, payload)


@router.get("/bill-payments")
@ai_tool(description="List scheduled and completed bill payments", name="list_bill_payments")
async def list_bill_payments(
    restaurant_id: int,
    invoice_id: int | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await purchase_service.list_bill_payments(session, restaurant_id, invoice_id)


@router.get("/labor/summary")
@ai_tool(description="Calculate labor cost summaries", name="labor_summary")
async def labor_summary(
    restaurant_id: int,
    start_date: date,
    end_date: date,
    session: AsyncSession = Depends(get_session),
):
    return await labor_service.labor_cost_summary(session, restaurant_id, start_date, end_date)


@router.get("/labor/prime-cost")
@ai_tool(description="Calculate food plus labor prime cost", name="calculate_prime_cost")
async def calculate_prime_cost(
    restaurant_id: int,
    start_date: date,
    end_date: date,
    session: AsyncSession = Depends(get_session),
):
    return await labor_service.prime_cost_summary(session, restaurant_id, start_date, end_date)


@router.post("/labor/import")
@ai_tool(description="Import labor data from supported systems", name="import_labor_batch")
async def import_labor_batch(payload: LaborImportCreate, session: AsyncSession = Depends(get_session)):
    return await labor_service.import_labor_data(session, payload)


@router.get("/labor/imports")
@ai_tool(description="List labor system imports", name="list_labor_imports")
async def list_labor_imports(restaurant_id: int, session: AsyncSession = Depends(get_session)):
    return await labor_service.list_labor_imports(session, restaurant_id)
