import json
import re
from io import BytesIO
from collections import defaultdict
from datetime import datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.accounting.common import get_supplier, row_dict, scalar_dict
from app.services.accounting.schemas import InvoiceLineCreate
from app.services.accounting.models import (
    AccountingExport,
    Invoice,
    InvoiceItem,
    Item,
    ItemCost,
    ItemStock,
    ItemTransaction,
    PurchaseOrder,
    UploadedDocument,
    PurchaseOrderItem,
    Restaurant,
    Supplier,
)


INVOICE_PATTERNS = {
    "supplier": re.compile(r"supplier\s*:\s*(.+)", re.I),
    "invoice_number": re.compile(r"(?:invoice|bill)\s*(?:number|no\.?|#)\s*:\s*(\S+)", re.I),
    "invoice_date": re.compile(r"(?:invoice|bill)\s*date\s*:\s*(\d{4}-\d{2}-\d{2})", re.I),
    "tax": re.compile(r"(?:tax|vat)\s*:\s*([\d.,]+)", re.I),
}
LINE_PATTERN = re.compile(
    r"item\s*:\s*(?P<name>[^|]+)\|\s*qty\s*:\s*(?P<quantity>[\d.]+)\s*\|"
    r"\s*unit\s*:\s*(?P<unit>\S+)\s*\|\s*price\s*:\s*(?P<unit_cost>[\d.]+)",
    re.I,
)


def extract_invoice_data(content: bytes) -> dict:
    if content.startswith(b"%PDF"):
        try:
            from pypdf import PdfReader
            text = "\n".join((page.extract_text() or "") for page in PdfReader(BytesIO(content)).pages)
        except Exception:
            text = ""
    else:
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            text = ""
    fields = {name: (match.group(1).strip() if (match := pattern.search(text)) else None)
              for name, pattern in INVOICE_PATTERNS.items()}
    lines = []
    for match in LINE_PATTERN.finditer(text):
        lines.append({
            "item_name": match.group("name").strip(),
            "quantity": Decimal(match.group("quantity")),
            "unit": match.group("unit"),
            "unit_cost": Decimal(match.group("unit_cost")),
        })
    if fields["tax"]:
        fields["tax"] = Decimal(fields["tax"].replace(",", ""))
    fields["lines"] = lines
    fields["complete"] = bool(fields["supplier"] and fields["invoice_number"] and lines)
    return fields


async def _supplier_by_name(session: AsyncSession, name: str) -> Supplier | None:
    return await session.scalar(select(Supplier).where(func.lower(Supplier.name) == name.lower()))


async def _item_by_name(session: AsyncSession, name: str) -> Item | None:
    return await session.scalar(select(Item).where(func.lower(Item.name) == name.lower()))


async def upload_invoice(
    session: AsyncSession, payload, upload, source_channel: str, *, restaurant_id: int
) -> dict:
    extracted = {}
    filename = "invoice.txt"
    content_type = getattr(upload, "content_type", "text/plain")
    size_bytes = 0
    if upload is not None:
        content = await upload.read()
        filename = upload.filename or filename
        content_type = upload.content_type or content_type
        size_bytes = len(content)
        extracted = extract_invoice_data(content)
        if not extracted["complete"] and not payload.lines:
            raise HTTPException(
                422,
                "Invoice extraction failed. Supply supplier, invoice number, date and at least one line, or upload structured text.",
            )
        if extracted["complete"]:
            supplier = await _supplier_by_name(session, extracted["supplier"])
            if supplier is None:
                raise HTTPException(404, f"Supplier '{extracted['supplier']}' not found")
            payload.supplier_id = supplier.id
            payload.invoice_number = extracted["invoice_number"]
            payload.invoice_date = datetime.strptime(extracted["invoice_date"], "%Y-%m-%d").date()
            payload.tax = extracted["tax"] or Decimal("0")
            payload.lines = []
            for line in extracted["lines"]:
                item = await _item_by_name(session, line.pop("item_name"))
                if item is None:
                    raise HTTPException(404, f"Item '{item.name}' not found")
                line["item_id"] = item.id
                payload.lines.append(InvoiceLineCreate(purchase_order_item_id=None, **line))
        else:
            extracted["extraction_complete"] = False
    result = await create_invoice(session, payload, restaurant_id=restaurant_id)
    document = UploadedDocument(
        restaurant_id=restaurant_id,
        target_table="invoices",
        target_id=result["invoice"]["id"],
        source_channel=source_channel,
        filename=filename,
        content_type=content_type,
        size_bytes=size_bytes,
        classification="invoice",
        classification_confidence=Decimal("1.0000"),
        classification_data={"source": source_channel},
        extraction_method="structured_text" if extracted.get("complete") else "manual_supplement",
        extraction_data=extracted,
    )
    session.add(document)
    await session.commit()
    result["document_id"] = document.id
    result["source_channel"] = source_channel
    return result


async def create_invoice(
    session: AsyncSession, payload, *, restaurant_id: int
) -> dict:
    await get_supplier(session, payload.supplier_id, restaurant_id)
    if await session.get(Restaurant, restaurant_id) is None:
        raise HTTPException(404, "Restaurant not found")
    if not payload.lines:
        raise HTTPException(422, "An invoice needs at least one line")

    item_ids = {line.item_id for line in payload.lines}
    item_rows = (await session.scalars(select(Item).where(Item.id.in_(item_ids)))).all()
    items = {item.id: item for item in item_rows}
    if len(items) != len(item_ids):
        raise HTTPException(404, "One or more items not found")

    po_items = {}
    if payload.purchase_order_id:
        rows = (await session.scalars(select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == payload.purchase_order_id))).all()
        po_items = {row.item_id: row for row in rows}

    subtotal = sum((line.unit_cost * line.quantity for line in payload.lines), Decimal("0"))
    invoice = Invoice(
        restaurant_id=restaurant_id,
        supplier_id=payload.supplier_id,
        purchase_order_id=payload.purchase_order_id,
        invoice_number=payload.invoice_number,
        status="posted",
        invoice_date=payload.invoice_date,
        due_date=payload.due_date,
        subtotal=subtotal,
        tax=payload.tax,
        total=subtotal + payload.tax,
        currency=payload.currency,
        notes=payload.notes,
    )
    session.add(invoice)
    await session.flush()

    for line in payload.lines:
        po_item = po_items.get(line.item_id)
        if line.purchase_order_item_id:
            po_item = await session.get(PurchaseOrderItem, line.purchase_order_item_id)
            if po_item is None or po_item.purchase_order_id != payload.purchase_order_id:
                raise HTTPException(422, "Invoice line does not match the purchase order")
        invoice_item = InvoiceItem(
            invoice_id=invoice.id,
            item_id=line.item_id,
            purchase_order_item_id=po_item.id if po_item else None,
            quantity=line.quantity,
            unit_cost=line.unit_cost,
            line_total=line.unit_cost * line.quantity,
            currency=payload.currency,
        )
        session.add(invoice_item)
        session.add(ItemCost(
            restaurant_id=restaurant_id,
            item_id=line.item_id,
            supplier_id=payload.supplier_id,
            invoice_item_id=invoice_item.id,
            unit_cost=line.unit_cost,
            currency=payload.currency,
        ))
        if po_item:
            po_item.quantity_invoiced += line.quantity
        stock = await session.scalar(select(ItemStock).where(
            ItemStock.restaurant_id == restaurant_id,
            ItemStock.item_id == line.item_id,
        ))
        if stock is None:
            stock = ItemStock(restaurant_id=restaurant_id, item_id=line.item_id, quantity=0, par_quantity=0)
            session.add(stock)
            await session.flush()
        stock.quantity += line.quantity
        session.add(ItemTransaction(
            restaurant_id=restaurant_id,
            item_id=line.item_id,
            transaction_type="purchase",
            quantity_delta=line.quantity,
            reason=f"Invoice {payload.invoice_number}",
            invoice_item_id=invoice_item.id,
        ))

    await session.commit()
    return await get_invoice_detail(session, invoice.id)


async def list_invoices(session: AsyncSession, restaurant_id: int, supplier_id: int | None = None) -> list[dict]:
    query = select(Invoice).where(Invoice.restaurant_id == restaurant_id)
    if supplier_id:
        query = query.where(Invoice.supplier_id == supplier_id)
    invoices = (await session.scalars(query.order_by(Invoice.invoice_date.desc(), Invoice.id.desc()))).all()
    result = []
    for invoice in invoices:
        data = scalar_dict(invoice)
        supplier = await session.get(Supplier, invoice.supplier_id)
        data["supplier_name"] = supplier.name if supplier else None
        result.append(data)
    return result


async def get_invoice_detail(
    session: AsyncSession, invoice_id: int, restaurant_id: int | None = None
) -> dict:
    query = select(Invoice).where(Invoice.id == invoice_id)
    if restaurant_id is not None:
        query = query.where(Invoice.restaurant_id == restaurant_id)
    invoice = await session.scalar(query)
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    supplier = await session.get(Supplier, invoice.supplier_id)
    items = (await session.scalars(select(InvoiceItem).where(InvoiceItem.invoice_id == invoice_id))).all()
    line_data = []
    for item in items:
        values = scalar_dict(item)
        internal = await session.get(Item, item.item_id)
        values["item_name"] = internal.name if internal else None
        values["category"] = internal.category if internal else None
        previous_cost = await session.scalar(
            select(ItemCost)
            .where(
                ItemCost.item_id == item.item_id,
                ItemCost.invoice_item_id != item.id,
            )
            .order_by(ItemCost.effective_at.desc(), ItemCost.id.desc())
        )
        values["previous_unit_cost"] = previous_cost.unit_cost if previous_cost else None
        line_data.append(values)

    document = await session.scalar(
        select(UploadedDocument).where(
            UploadedDocument.target_table == "invoices",
            UploadedDocument.target_id == invoice_id,
        )
    )
    purchase_order = (
        await session.get(PurchaseOrder, invoice.purchase_order_id)
        if invoice.purchase_order_id
        else None
    )
    return {
        "invoice": {
            **scalar_dict(invoice),
            "supplier_name": supplier.name if supplier else None,
            "purchase_order_number": purchase_order.order_number if purchase_order else None,
        },
        "supplier": scalar_dict(supplier) if supplier else None,
        "lines": line_data,
        "paid_amount": await _paid_amount(session, invoice),
        "document": {
            "filename": document.filename,
            "content_type": document.content_type,
            "classification": document.classification,
            "classification_confidence": document.classification_confidence,
        } if document else None,
    }


async def _paid_amount(session: AsyncSession, invoice) -> Decimal:
    from app.services.accounting.models import BillPayment
    query = select(func.coalesce(func.sum(BillPayment.amount), 0)).where(
        BillPayment.invoice_id == invoice.id,
        BillPayment.status.in_(["scheduled", "paid"]),
    )
    return Decimal(str(await session.scalar(query)))


async def supplier_invoice_history(session: AsyncSession, restaurant_id: int, supplier_id: int) -> dict:
    supplier = await get_supplier(session, supplier_id, restaurant_id)
    invoices = await list_invoices(session, restaurant_id, supplier_id)
    return {
        "supplier": scalar_dict(supplier),
        "invoice_count": len(invoices),
        "total": sum(invoice["total"] for invoice in invoices),
        "invoices": invoices,
    }


async def price_comparison(
    session: AsyncSession, item_id: int | None = None, *, restaurant_id: int
) -> list[dict]:
    query = (
        select(
            ItemCost.item_id,
            Item.name,
            ItemCost.supplier_id,
            Supplier.name.label("supplier_name"),
            func.avg(ItemCost.unit_cost).label("average_unit_cost"),
            func.min(ItemCost.unit_cost).label("lowest_unit_cost"),
            func.max(ItemCost.unit_cost).label("highest_unit_cost"),
            func.count().label("sample_count"),
        )
        .join(Item, Item.id == ItemCost.item_id)
        .join(Supplier, Supplier.id == ItemCost.supplier_id)
        .group_by(ItemCost.item_id, Item.name, ItemCost.supplier_id, Supplier.name)
        .where(ItemCost.restaurant_id == restaurant_id)
        .order_by(Item.name, func.avg(ItemCost.unit_cost))
    )
    if item_id:
        query = query.where(ItemCost.item_id == item_id)
    return [row_dict(row) for row in await session.execute(query)]


async def unexpected_price_increases(
    session: AsyncSession,
    threshold_pct: Decimal = Decimal("10"),
    *,
    restaurant_id: int,
) -> list[dict]:
    by_item: dict[int, list[ItemCost]] = defaultdict(list)
    costs = (
        await session.scalars(
            select(ItemCost)
            .where(ItemCost.restaurant_id == restaurant_id)
            .order_by(ItemCost.effective_at)
        )
    ).all()
    for cost in costs:
        by_item[cost.item_id].append(cost)
    alerts = []
    item_ids = list(by_item)
    names = {item.id: item.name for item in (await session.scalars(select(Item).where(Item.id.in_(item_ids)))).all()} if item_ids else {}
    for item_id, item_costs in by_item.items():
        if len(item_costs) < 2:
            continue
        previous, latest = item_costs[-2], item_costs[-1]
        if previous.unit_cost == 0:
            continue
        increase_pct = (latest.unit_cost - previous.unit_cost) / previous.unit_cost * 100
        if increase_pct >= threshold_pct:
            alerts.append({
                "item_id": item_id,
                "item_name": names.get(item_id),
                "previous_unit_cost": previous.unit_cost,
                "latest_unit_cost": latest.unit_cost,
                "increase_pct": increase_pct,
                "effective_at": latest.effective_at,
            })
    return sorted(alerts, key=lambda alert: alert["increase_pct"], reverse=True)


async def item_price_history(
    session: AsyncSession, item_id: int, *, restaurant_id: int
) -> list[dict]:
    if await session.get(Item, item_id) is None:
        raise HTTPException(404, "Item not found")
    query = (
        select(ItemCost, Supplier.name.label("supplier_name"))
        .join(Supplier, Supplier.id == ItemCost.supplier_id, isouter=True)
        .where(
            ItemCost.item_id == item_id,
            ItemCost.restaurant_id == restaurant_id,
        )
        .order_by(ItemCost.effective_at.desc())
    )
    rows = await session.execute(query)
    history = []
    for cost, supplier_name in rows:
        data = scalar_dict(cost)
        data["supplier_name"] = supplier_name
        history.append(data)
    return history


async def export_invoice(
    session: AsyncSession, invoice_id: int, payload, *, restaurant_id: int
) -> dict:
    invoice = await get_invoice_detail(session, invoice_id, restaurant_id)
    integration = AccountingExport(
        invoice_id=invoice_id,
        target=payload.target,
        external_id=payload.external_id,
        status="exported",
        request_data=payload.request_data or {"invoice_id": invoice_id},
        response_data={"accepted": True},
    )
    session.add(integration)
    await session.commit()
    await session.refresh(integration)
    return {"integration": scalar_dict(integration), "invoice": invoice}


async def list_integrations(
    session: AsyncSession, invoice_id: int | None = None, *, restaurant_id: int
) -> list[dict]:
    query = (
        select(AccountingExport)
        .outerjoin(Invoice, Invoice.id == AccountingExport.invoice_id)
        .outerjoin(PurchaseOrder, PurchaseOrder.id == AccountingExport.purchase_order_id)
        .where(
            (Invoice.restaurant_id == restaurant_id)
            | (PurchaseOrder.restaurant_id == restaurant_id)
        )
        .order_by(AccountingExport.created_at.desc())
    )
    if invoice_id:
        query = query.where(AccountingExport.invoice_id == invoice_id)
    return [scalar_dict(row) for row in (await session.scalars(query)).all()]
