import re
import time
import uuid
from datetime import date, datetime
from html import unescape
from html.parser import HTMLParser
from decimal import Decimal, InvalidOperation
from typing import AsyncGenerator

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import func, select

from app.services.accounting.models import Invoice, InvoiceItem, Item, ItemCost, ItemStock, ItemTransaction, PurchaseOrder, PurchaseOrderItem, Supplier, UploadedDocument
from app.services.documents import classify_document_text, classify_image_bytes, parse_document_async
from app.services.traces import service as trace_service


FIELD_PATTERNS = {
    "supplier": re.compile(r"(?:supplier|vendor)\s*:\s*(.+)", re.I),
    "invoice_number": re.compile(r"(?:invoice|bill)\s*(?:number|no\.?|#)\s*:\s*(\S+)", re.I),
    "invoice_date": re.compile(r"(?:invoice|bill)\s*date\s*:\s*([^|\n]+)", re.I),
    "due_date": re.compile(r"(?:due|payment)\s*date\s*:\s*([^|\n]+)", re.I),
    "order_number": re.compile(r"(?:purchase\s*order|p\.?o\.?|order)\s*(?:number|no\.?|#)\s*:\s*(\S+)", re.I),
    "order_date": re.compile(r"(?:order|p\.?o\.?)\s*date\s*:\s*([^|\n]+)", re.I),
    "tax": re.compile(r"(?:tax|vat)\s*:\s*([\d.,]+)", re.I),
    "total": re.compile(r"(?:total|amount\s+due)\s*:\s*([\d.,]+)", re.I),
}
LABELED_LINE = re.compile(
    r"item\s*:\s*(?P<name>[^|]+)\|?\s*qty(?:uantity)?\s*:\s*(?P<quantity>[\d.]+)\s*\|?\s*"
    r"(?:unit|uom)\s*:\s*(?P<unit>\S+)\s*\|?\s*(?:price|unit(?:\s*cost)?)\s*:\s*(?P<unit_cost>[\d.,]+)",
    re.I,
)
TABLE_LINE = re.compile(
    r"^(?P<name>.+?)\s{2,}\|?\s*(?P<quantity>[\d.]+)\s*\|?\s*(?P<unit>[A-Za-z]+)\s*\|?\s*"
    r"(?:\$)?(?P<unit_cost>[\d.,]+)(?:\s*\|?\s*(?:\$)?[\d.,]+)?$"
)


class _HTMLTableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self._row = None
        self._cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in {"td", "th"} and self._row is not None:
            self._cell = []

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag):
        if tag in {"td", "th"} and self._row is not None and self._cell is not None:
            value = " ".join("".join(self._cell).split())
            self._row.append(value)
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None
            self._cell = None


def _html_table_rows(text: str) -> list[list[str]]:
    parser = _HTMLTableParser()
    parser.feed(text)
    parser.close()
    return parser.rows


def _clean_html_text(text: str) -> str:
    text = re.sub(r"(?i)\s*<(?:b|strong)>", lambda match: "\n" + match.group(0).strip(), text)
    text = re.sub(r"(?i)\s*<table>", "\n<table>", text)
    text = re.sub(r"(?i)</t[dh]>", " | ", text)
    text = re.sub(r"(?i)</tr>", "\n", text)
    text = re.sub(r"<[^>]+>", " ", text)
    return unescape(text)


def _pattern_value(text: str, name: str) -> str | None:
    match = FIELD_PATTERNS[name].search(text)
    return match.group(1).strip() if match else None


def _decimal(value: str | None) -> Decimal | None:
    if not value:
        return None
    try:
        return Decimal(value.replace(",", "").replace("$", ""))
    except InvalidOperation:
        return None


def _date(value: str | None) -> date | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    value = value.strip().rstrip(".,")
    for date_format in ("%Y-%m-%d", "%m/%d/%Y", "%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(value, date_format).date()
        except ValueError:
            continue
    return None


def _supplier_name_from_text(text: str) -> str | None:
    bold_match = re.search(r"<(?:strong|b)>(.*?)</(?:strong|b)>", text, re.I | re.S)
    if bold_match:
        bold_text = " ".join(_clean_html_text(bold_match.group(1)).split())
        if bold_text and not re.search(r"^\s*(?:invoice|bill|remit)\b", bold_text, re.I):
            return bold_text[:180]

    lines = [" ".join(line.split()) for line in _clean_html_text(text).splitlines()]
    lines = [line.strip(" •-#") for line in lines if line.strip(" •-#")]
    company_pattern = re.compile(
        r"\b(?:inc|llc|ltd|corp|company|co\.?|foods|produce|distribut\w*|restaurant)\b",
        re.I,
    )
    for line in lines[:5]:
        if company_pattern.search(line):
            return line[:180]
    return lines[0][:180] if lines else None


def _summary_value(rows: list[list[str]], labels: tuple[str, ...]) -> Decimal | None:
    for row in rows:
        if len(row) < 2:
            continue
        if any(re.search(label, row[0], re.I) for label in labels):
            return _decimal(row[1])
    return None


def _json_safe(value):
    """Convert Python values produced by parsing into JSON-compatible values."""
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(item) for item in value]
    if isinstance(value, (date, datetime, uuid.UUID)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return value


def _html_line_items(rows: list[list[str]]) -> list[dict]:
    header_index = None
    for index, row in enumerate(rows):
        lower = [cell.lower() for cell in row]
        if any(cell.startswith("item #") for cell in lower) and any("description" in cell for cell in lower):
            header_index = index
            break
    if header_index is None:
        return []

    header = [cell.lower() for cell in rows[header_index]]
    column_names = {
        "item_number": next((index for index, cell in enumerate(header) if cell.startswith("item #")), None),
        "quantity_ordered": next((index for index, cell in enumerate(header) if "ord" in cell), None),
        "quantity_shipped": next((index for index, cell in enumerate(header) if "shp" in cell), None),
        "pack_size": next((index for index, cell in enumerate(header) if "pack" in cell and "size" in cell), None),
        "description": next((index for index, cell in enumerate(header) if "description" in cell), None),
        "unit_cost": next((index for index, cell in enumerate(header) if "unit price" in cell), None),
        "line_total": next((index for index, cell in enumerate(header) if "ext. price" in cell or "ext price" in cell), None),
    }
    if column_names["item_number"] is None or column_names["description"] is None:
        return []

    lines = []
    for row in rows[header_index + 1:]:
        if len(row) <= max(column_names["item_number"], column_names["description"]):
            continue
        if not re.fullmatch(r"[A-Za-z0-9-]+", row[column_names["item_number"]].strip()):
            continue

        description = row[column_names["description"]].strip()
        if not description:
            continue

        quantity_value = None
        if column_names["quantity_shipped"] is not None:
            quantity_value = _decimal(row[column_names["quantity_shipped"]])
        if quantity_value is None and column_names["quantity_ordered"] is not None:
            quantity_value = _decimal(row[column_names["quantity_ordered"]])
        if quantity_value is None or quantity_value <= 0:
            continue

        unit_cost = None
        if column_names["unit_cost"] is not None:
            unit_cost = _decimal(row[column_names["unit_cost"]])
        if unit_cost is None and column_names["line_total"] is not None:
            unit_cost = _decimal(row[column_names["line_total"]])
            if unit_cost is not None:
                unit_cost = unit_cost / quantity_value
        if unit_cost is None:
            continue

        pack_size = row[column_names["pack_size"]] if column_names["pack_size"] is not None else ""
        unit_parts = pack_size.split("/")[-1].strip().split()
        unit = unit_parts[-1].strip(".,") if unit_parts else "ea"

        line = {
            "item_name": description,
            "quantity": quantity_value,
            "unit": unit or "ea",
            "unit_cost": unit_cost,
        }
        if column_names["line_total"] is not None:
            line["line_total"] = _decimal(row[column_names["line_total"]])
        lines.append(line)
    return lines


async def _find_or_create_supplier(
    session: AsyncSession,
    restaurant_id: int,
    supplier_name: str,
) -> Supplier:
    supplier = await session.scalar(
        select(Supplier).where(
            Supplier.restaurant_id == restaurant_id,
            func.lower(Supplier.name) == supplier_name.lower(),
        )
    )
    if supplier is None:
        supplier = Supplier(
            restaurant_id=restaurant_id,
            name=supplier_name,
            active=True,
        )
        session.add(supplier)
        await session.flush()
    return supplier


async def _find_or_create_item(session: AsyncSession, line: dict) -> Item:
    item_name = line["item_name"]
    item = await session.scalar(select(Item).where(func.lower(Item.name) == item_name.lower()))
    if item is None:
        item = Item(
            name=item_name,
            category="Purchased",
            base_unit=line.get("unit", "ea"),
            description="Created from document extraction",
        )
        session.add(item)
        await session.flush()
    return item
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def extract_accounting_fields(text: str) -> dict:
    table_rows = _html_table_rows(text)
    plain_text = _clean_html_text(text)
    fields = {name: _pattern_value(plain_text, name) for name in FIELD_PATTERNS}
    fields["supplier"] = fields["supplier"] or _supplier_name_from_text(text)
    fields["invoice_date"] = _date(fields["invoice_date"])
    fields["due_date"] = _date(fields["due_date"])
    fields["order_date"] = _date(fields["order_date"])
    fields["tax"] = fields["tax"] or _summary_value(table_rows, (r"\btax\b", r"\bvat\b"))
    fields["total"] = fields["total"] or _summary_value(
        table_rows,
        (r"total\s+invoice", r"amount\s+due", r"^total\b"),
    )

    lines = _html_line_items(table_rows)
    if not lines:
        for line in plain_text.splitlines():
            match = LABELED_LINE.search(line) or TABLE_LINE.match(line.strip())
            if not match:
                continue
            unit_cost = _decimal(match.group("unit_cost"))
            if unit_cost is None:
                continue
            lines.append({
                "item_name": match.group("name").strip(" |"),
                "quantity": Decimal(match.group("quantity")),
                "unit": match.group("unit"),
                "unit_cost": unit_cost,
            })

    fields["lines"] = lines
    fields["complete"] = bool((fields["invoice_number"] or fields["order_number"]) and lines)
    return fields


def _extracted_accounting_type(text: str, classification: str) -> str:
    if classification in {"invoice", "purchase_order"}:
        return classification
    lower_text = text.lower()
    if FIELD_PATTERNS["invoice_number"].search(lower_text) or "invoice" in lower_text:
        return "invoice"
    if FIELD_PATTERNS["order_number"].search(lower_text) or "purchase order" in lower_text:
        return "purchase_order"
    return "asis"


async def _classification(
    upload: UploadFile,
    content: bytes,
    parsed_text: str,
) -> tuple[str, Decimal | None, dict]:
    content_type = upload.content_type or ""
    if content_type.startswith("image/"):
        try:
            result = await classify_image_bytes(content, content_type)
            return result["destination"], Decimal(str(result["confidence"])), result
        except HTTPException as image_error:
            if not parsed_text:
                raise
            try:
                result = await classify_document_text(parsed_text, filename=upload.filename)
                return result["destination"], Decimal(str(result["confidence"])), {
                    **result,
                    "fallback_from": "image",
                    "fallback_reason": image_error.detail,
                }
            except HTTPException:
                raise image_error from None

    result = await classify_document_text(parsed_text, filename=upload.filename)
    return result["destination"], Decimal(str(result["confidence"])), result


async def _save_invoice(session: AsyncSession, restaurant_id: int, fields: dict) -> dict:
    supplier_name = fields.get("supplier")
    supplier = await _find_or_create_supplier(
        session,
        restaurant_id,
        supplier_name or "Unknown Supplier",
    )

    subtotal = sum(
        (line["quantity"] * line["unit_cost"] for line in fields.get("lines", [])),
        Decimal("0"),
    )
    tax = fields.get("tax") or Decimal("0")
    total = fields.get("total")
    if total is None:
        total = subtotal + tax

    invoice_number = fields.get("invoice_number") or f"DOC-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    existing_invoice = await session.scalar(
        select(Invoice).where(
            Invoice.restaurant_id == restaurant_id,
            Invoice.supplier_id == supplier.id,
            Invoice.invoice_number == invoice_number,
        )
    )
    if existing_invoice is not None:
        return {"id": existing_invoice.id}

    invoice = Invoice(
        restaurant_id=restaurant_id,
        supplier_id=supplier.id,
        invoice_number=invoice_number,
        invoice_date=_date(fields.get("invoice_date")) or date.today(),
        due_date=_date(fields.get("due_date")),
        subtotal=subtotal,
        tax=tax,
        total=total,
        notes="Created from document extraction",
    )
    session.add(invoice)
    await session.flush()

    for line in fields["lines"]:
        item = await _find_or_create_item(session, line)
        invoice_item = InvoiceItem(
            invoice_id=invoice.id,
            item_id=item.id,
            quantity=line["quantity"],
            unit=line.get("unit", "ea"),
            unit_cost=line["unit_cost"],
            line_total=line["quantity"] * line["unit_cost"],
        )
        session.add(invoice_item)
        await session.flush()

        session.add(ItemCost(
            restaurant_id=restaurant_id,
            item_id=item.id,
            supplier_id=supplier.id,
            invoice_item_id=invoice_item.id,
            unit_cost=line["unit_cost"],
            source=invoice_number,
            currency=invoice.currency,
        ))

        stock = await session.scalar(
            select(ItemStock).where(
                ItemStock.restaurant_id == restaurant_id,
                ItemStock.item_id == item.id,
            )
        )
        if stock is None:
            stock = ItemStock(
                restaurant_id=restaurant_id,
                item_id=item.id,
                quantity=Decimal("0"),
                par_quantity=Decimal("0"),
                par_unit=line.get("unit", "ea"),
            )
            session.add(stock)
            await session.flush()
        stock.quantity += line["quantity"]

        session.add(ItemTransaction(
            restaurant_id=restaurant_id,
            item_id=item.id,
            transaction_type="purchase",
            quantity_delta=line["quantity"],
            unit_cost=line["unit_cost"],
            reason=f"Invoice {invoice_number}",
            invoice_item_id=invoice_item.id,
            reference=invoice_number,
        ))
    await session.commit()
    return {"id": invoice.id}


async def _save_purchase_order(session: AsyncSession, restaurant_id: int, fields: dict) -> dict:
    supplier_name = fields.get("supplier")
    supplier = await _find_or_create_supplier(
        session,
        restaurant_id,
        supplier_name or "Unknown Supplier",
    )

    order_number = fields.get("order_number") or f"DOC-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    existing_order = await session.scalar(
        select(PurchaseOrder).where(
            PurchaseOrder.restaurant_id == restaurant_id,
            PurchaseOrder.supplier_id == supplier.id,
            PurchaseOrder.order_number == order_number,
        )
    )
    if existing_order is not None:
        return {"purchase_order": {"id": existing_order.id}}

    order = PurchaseOrder(
        restaurant_id=restaurant_id,
        supplier_id=supplier.id,
        order_number=order_number,
        status="received",
        order_date=_date(fields.get("order_date")) or date.today(),
        notes="Created from document extraction",
    )
    session.add(order)
    await session.flush()
    for line in fields.get("lines", []):
        item = await _find_or_create_item(session, line)
        session.add(PurchaseOrderItem(
            purchase_order_id=order.id,
            item_id=item.id,
            quantity_ordered=line["quantity"],
            ordered_unit_cost=line["unit_cost"],
        ))
    await session.commit()
    return {"purchase_order": {"id": order.id}}


async def ingest_accounting_document(
    session: AsyncSession,
    *,
    restaurant_id: int,
    upload: UploadFile,
    source: str = "accounting",
) -> dict:
    content = await upload.read()
    parsed = await parse_document_async(content, filename=upload.filename, content_type=upload.content_type)
    classification_label, classification_confidence, classification_data = await _classification(upload, content, parsed.text)
    fields = extract_accounting_fields(parsed.text)

    destination = _extracted_accounting_type(parsed.text, classification_label)
    target_table = "invoices" if destination == "invoice" else "purchase_orders" if destination == "purchase_order" else None
    target_id = None
    routing_error = None
    if destination == "invoice":
        try:
            invoice = await _save_invoice(session, restaurant_id, fields)
            target_id = invoice["id"]
        except HTTPException as exc:
            routing_error = exc.detail
            target_table = None
    elif destination == "purchase_order":
        try:
            order = await _save_purchase_order(session, restaurant_id, fields)
            target_id = order["purchase_order"]["id"]
        except HTTPException as exc:
            routing_error = exc.detail
            target_table = None

    document = UploadedDocument(
        restaurant_id=restaurant_id,
        source=source,
        filename=upload.filename or parsed.filename,
        content_type=upload.content_type or parsed.content_type,
        size_bytes=parsed.size_bytes,
        classification=destination,
        classification_confidence=classification_confidence,
        classification_data=classification_data,
        extraction_method="reducto",
        extraction_data=parsed.result | {"text": parsed.text, "fields": fields},
        target_table=target_table,
        target_id=target_id,
    )
    session.add(document)
    await session.commit()

    return {
        **{
            column: getattr(document, column)
            for column in ("id", "filename", "content_type", "size_bytes", "classification", "classification_confidence", "target_table", "target_id")
        },
        "classification_data": classification_data,
        "extraction": {"text": parsed.text, "fields": fields, "job_id": parsed.job_id, "method": "reducto"},
        "routing_error": routing_error,
    }


async def ingest_accounting_document_stream(
    session: AsyncSession,
    *,
    restaurant_id: int,
    upload: UploadFile,
    source: str = "accounting",
) -> AsyncGenerator[dict, None]:
    """Streaming version of ingest_accounting_document that yields progress events."""

    async def emit(step: str, status: str, **details):
        yield {"step": step, "status": status, **details}

    trace_context = await trace_service.start_chat_turn(
        session, f"Document upload: {upload.filename}", channel="document_upload",
    )

    async def span(name: str, input_data: str):
        return await trace_service.start_llm_span(
            session, trace_context, name=name, message=input_data,
            model="pipeline", provider="chefvision",
        )

    # Step 1: Read file
    started = time.perf_counter()
    yield {"step": "read", "status": "running", "filename": upload.filename}
    content = await upload.read()
    read_ms = int((time.perf_counter() - started) * 1000)
    yield {"step": "read", "status": "done", "filename": upload.filename, "size_bytes": len(content), "duration_ms": read_ms}

    # Step 2: Parse with Reducto
    started = time.perf_counter()
    yield {"step": "parse", "status": "running", "message": "Processing…"}
    parse_span = await span("Document processing", f"filename={upload.filename} size={len(content)}")
    try:
        parsed = await parse_document_async(content, filename=upload.filename, content_type=upload.content_type)
        parse_ms = int((time.perf_counter() - started) * 1000)
        text_length = len(parsed.text)
        await trace_service.finish_llm_span(
            session, parse_span, output_text=f"Extracted {text_length} chars",
            usage={"prompt_tokens": len(content) // 4, "completion_tokens": text_length // 4, "total_tokens": (len(content) + text_length) // 4},
        )
        yield {"step": "parse", "status": "done", "text_length": text_length, "duration_ms": parse_ms, "message": f"Extracted {text_length} characters"}
    except Exception as exc:
        await trace_service.fail_llm_span(session, parse_span, error=exc)
        yield {"step": "parse", "status": "error", "message": str(exc)}
        return

    # Step 3: Classify with SubQ
    started = time.perf_counter()
    yield {"step": "classify", "status": "running", "message": "Classifying document type…"}
    classify_span = await span("SubQ classify", f"filename={upload.filename} text_length={text_length}")
    try:
        classification_label, classification_confidence, classification_data = await _classification(upload, content, parsed.text)
        classify_ms = int((time.perf_counter() - started) * 1000)
        await trace_service.finish_llm_span(
            session, classify_span, output_text=f"{classification_label} ({classification_confidence:.0%})",
            usage=classification_data.get("answers", {}).get("destination", {}),
        )
        yield {"step": "classify", "status": "done", "classification": classification_label, "confidence": float(classification_confidence or 0), "duration_ms": classify_ms, "message": f"Classified as {classification_label}"}
    except Exception as exc:
        await trace_service.fail_llm_span(session, classify_span, error=exc)
        yield {"step": "classify", "status": "error", "message": str(exc)}
        return

    # Step 4: Extract fields
    started = time.perf_counter()
    yield {"step": "extract", "status": "running", "message": "Extracting invoice fields…"}
    fields = extract_accounting_fields(parsed.text)
    extract_ms = int((time.perf_counter() - started) * 1000)
    line_count = len(fields.get("lines", []))
    yield {"step": "extract", "status": "done", "line_count": line_count, "duration_ms": extract_ms, "message": f"Found {line_count} lines, invoice #{fields.get('invoice_number') or '—'}"}

    # Step 5: Route and save
    started = time.perf_counter()
    destination = _extracted_accounting_type(parsed.text, classification_label)
    yield {"step": "route", "status": "running", "destination": destination, "message": f"Saving as {destination}…"}
    route_span = await span(f"Route {destination}", f"destination={destination} lines={line_count}")
    target_table = "invoices" if destination == "invoice" else "purchase_orders" if destination == "purchase_order" else None
    target_id = None
    routing_error = None
    try:
        if destination == "invoice":
            invoice = await _save_invoice(session, restaurant_id, fields)
            target_id = invoice["id"]
        elif destination == "purchase_order":
            order = await _save_purchase_order(session, restaurant_id, fields)
            target_id = order["purchase_order"]["id"]
        route_ms = int((time.perf_counter() - started) * 1000)
        await trace_service.finish_llm_span(
            session, route_span, output_text=f"Saved to {target_table}#{target_id}" if target_id else "Stored as-is",
        )
        yield {"step": "route", "status": "done", "target_table": target_table, "target_id": target_id, "duration_ms": route_ms, "message": f"Saved to {target_table}#{target_id}" if target_id else "Stored as-is"}
    except HTTPException as exc:
        routing_error = exc.detail
        target_table = None
        await trace_service.fail_llm_span(session, route_span, error=exc)
        yield {"step": "route", "status": "error", "message": str(exc.detail)}

    # Step 6: Store document record
    document = UploadedDocument(
        restaurant_id=restaurant_id, source=source, filename=upload.filename or parsed.filename,
        content_type=upload.content_type or parsed.content_type, size_bytes=parsed.size_bytes,
            classification=destination, classification_confidence=classification_confidence,
            classification_data=_json_safe(classification_data), extraction_method="reducto",
            extraction_data=_json_safe(parsed.result | {"text": parsed.text, "fields": fields}),
        target_table=target_table, target_id=target_id,
    )
    session.add(document)
    await session.commit()

    await trace_service.finish_chat_turn(session, trace_context, reply=f"Uploaded {upload.filename} → {destination}")

    yield {
        "step": "done", "status": "done",
        "id": document.id, "filename": document.filename, "content_type": document.content_type,
        "size_bytes": document.size_bytes, "classification": destination,
        "classification_confidence": float(classification_confidence or 0),
        "target_table": target_table, "target_id": target_id,
        "classification_data": classification_data,
        "extraction": {"text": parsed.text, "fields": fields, "job_id": parsed.job_id, "method": "reducto"},
        "routing_error": routing_error,
    }
