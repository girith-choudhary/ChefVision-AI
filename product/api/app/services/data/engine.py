"""Normalized import and reporting functions for external data engines."""

from datetime import date
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.data.schemas import LaborEventIn, OrderIn, SalesIn


async def _require_exists(session: AsyncSession, table: str, record_id: int, label: str) -> None:
    result = await session.execute(
        text(f'SELECT 1 FROM "{table}" WHERE id = :record_id'), {"record_id": record_id}
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(422, f"{label} not found")


async def _require_recipe(session: AsyncSession, restaurant_id: int, recipe_id: int) -> None:
    result = await session.execute(
        text(
            "SELECT 1 FROM recipes WHERE id = :recipe_id AND restaurant_id = :restaurant_id"
        ),
        {"recipe_id": recipe_id, "restaurant_id": restaurant_id},
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(422, "Recipe not found for restaurant")


async def import_sales(
    session: AsyncSession, payload: SalesIn, *, kind: str, restaurant_id: int
) -> dict:
    """Import a POS receipt or PMIX record and create inventory sale usage."""
    if not payload.lines:
        raise HTTPException(422, "At least one sales line is required")
    recipes = {line.recipe_id for line in payload.lines}
    for recipe_id in recipes:
        await _require_recipe(session, restaurant_id, recipe_id)
    for line in payload.lines:
        if line.net_price != line.gross_price - line.discount:
            raise HTTPException(422, "Line net_price must equal gross_price minus discount")

    receipt_values = {**payload.model_dump(exclude={"lines"}), "restaurant_id": restaurant_id}
    result = await session.execute(
        text(
            "INSERT INTO customer_receipts (restaurant_id, receipt_number, business_date, channel, closed_at) "
            "VALUES (:restaurant_id, :receipt_number, :business_date, :channel, :closed_at) "
            "ON CONFLICT (restaurant_id, receipt_number) DO NOTHING RETURNING id"
        ),
        receipt_values,
    )
    receipt_id = result.scalar_one_or_none()
    if receipt_id is None:
        existing = await session.execute(
            text(
                "SELECT id FROM customer_receipts WHERE restaurant_id = :restaurant_id "
                "AND receipt_number = :receipt_number"
            ),
            receipt_values,
        )
        receipt_id = existing.scalar_one()

    imported_lines = 0
    inventory_transactions = 0
    for line in payload.lines:
        line_result = await session.execute(
            text(
                "INSERT INTO customer_receipt_items "
                "(customer_receipt_id, recipe_id, quantity, gross_price, discount, net_price) "
                "VALUES (:receipt_id, :recipe_id, :quantity, :gross_price, :discount, :net_price) "
                "ON CONFLICT (customer_receipt_id, recipe_id) DO NOTHING RETURNING id"
            ),
            {"receipt_id": receipt_id, **line.model_dump()},
        )
        receipt_item_id = line_result.scalar_one_or_none()
        if receipt_item_id is None:
            continue
        transaction_result = await session.execute(
            text(
                "INSERT INTO item_transactions "
                "(restaurant_id, item_id, transaction_type, quantity_delta, reason, customer_receipt_item_id, menu_item_id, occurred_at) "
                "SELECT :restaurant_id, recipe_item.item_id, 'sale_usage', -recipe_item.quantity, "
                ":reason, :receipt_item_id, :recipe_id, COALESCE(:closed_at, NOW()) "
                "FROM recipe_items WHERE recipe_id = :recipe_id"
            ),
            {
                "restaurant_id": restaurant_id,
                "reason": f"{kind} import",
                "receipt_item_id": receipt_item_id,
                "recipe_id": line.recipe_id,
                "closed_at": payload.closed_at,
            },
        )
        imported_lines += 1
        inventory_transactions += max(0, transaction_result.rowcount)
    return {
        "import_type": kind,
        "receipt_id": receipt_id,
        "imported_lines": imported_lines,
        "inventory_transactions_created": inventory_transactions,
    }


async def import_labor(session: AsyncSession, payload: LaborEventIn) -> dict:
    """Import one normalized labor clock event idempotently."""
    await _require_exists(session, "employees", payload.employee_id, "Employee")
    duplicate = await session.execute(
        text(
            "SELECT id FROM timesheets WHERE employee_id = :employee_id "
            "AND event_type = CAST(:event_type AS timesheet_event_type) AND event_at = :event_at"
        ),
        payload.model_dump(),
    )
    existing_id = duplicate.scalar_one_or_none()
    if existing_id is not None:
        return {"import_type": "labor", "timesheet_id": existing_id, "duplicate": True}

    result = await session.execute(
        text(
            "INSERT INTO timesheets (employee_id, event_type, event_at, source, notes) "
            "VALUES (:employee_id, CAST(:event_type AS timesheet_event_type), :event_at, :source, :notes) "
            "RETURNING id"
        ),
        payload.model_dump(),
    )
    return {"import_type": "labor", "timesheet_id": result.scalar_one(), "duplicate": False}


async def create_vendor_order(
    session: AsyncSession, payload: OrderIn, *, restaurant_id: int
) -> dict:
    """Create a vendor order and lines from a normalized integration payload."""
    if not payload.lines:
        raise HTTPException(422, "At least one order line is required")
    await _require_exists(session, "suppliers", payload.supplier_id, "Supplier")
    if payload.supplier_contract_id is not None:
        contract = await session.execute(
            text(
                "SELECT 1 FROM supplier_contracts WHERE id = :contract_id "
                "AND supplier_id = :supplier_id AND restaurant_id = :restaurant_id"
            ),
            {
                "contract_id": payload.supplier_contract_id,
                "supplier_id": payload.supplier_id,
                "restaurant_id": restaurant_id,
            },
        )
        if contract.scalar_one_or_none() is None:
            raise HTTPException(422, "Supplier contract not found for order")
    for line in payload.lines:
        await _require_exists(session, "items", line.item_id, "Item")

    existing = await session.execute(
        text("SELECT id FROM purchase_orders WHERE order_number = :order_number"),
        {"order_number": payload.order_number},
    )
    order_id = existing.scalar_one_or_none()
    if order_id is not None:
        return {"import_type": "vendor_order", "order_id": order_id, "duplicate": True}

    order_result = await session.execute(
        text(
            "INSERT INTO purchase_orders (restaurant_id, supplier_id, supplier_contract_id, "
            "order_number, status, order_date, expected_date, notes) "
            "VALUES (:restaurant_id, :supplier_id, :supplier_contract_id, :order_number, :status, "
            ":order_date, :expected_date, :notes) RETURNING id"
        ),
        {**payload.model_dump(exclude={"lines"}), "restaurant_id": restaurant_id},
    )
    order_id = order_result.scalar_one()
    for line in payload.lines:
        await session.execute(
            text(
                "INSERT INTO purchase_order_items (purchase_order_id, item_id, quantity_ordered, "
                "quantity_invoiced, ordered_unit_cost, currency) "
                "VALUES (:order_id, :item_id, :quantity_ordered, 0, :ordered_unit_cost, :currency)"
            ),
            {"order_id": order_id, **line.model_dump()},
        )
    return {"import_type": "vendor_order", "order_id": order_id, "duplicate": False}


async def daily_sales_report(
    session: AsyncSession, *, restaurant_id: int, business_date: date
) -> dict:
    """Report normalized POS and PMIX activity for one restaurant day."""
    result = await session.execute(
        text(
            "SELECT COUNT(DISTINCT r.id) AS receipt_count, "
            "COALESCE(SUM(i.quantity), 0)::numeric AS items_sold, "
            "COALESCE(SUM(i.net_price), 0)::numeric AS net_sales "
            "FROM customer_receipts r LEFT JOIN customer_receipt_items i ON i.customer_receipt_id = r.id "
            "WHERE r.restaurant_id = :restaurant_id AND r.business_date = :business_date"
        ),
        {"restaurant_id": restaurant_id, "business_date": business_date},
    )
    return {"restaurant_id": restaurant_id, "business_date": business_date, **dict(result.mappings().one())}


async def invoice_transfer(session: AsyncSession, *, restaurant_id: int, invoice_id: int) -> dict:
    """Create a normalized export envelope for a supported accounting system."""
    invoice_result = await session.execute(
        text("SELECT * FROM invoices WHERE id = :invoice_id AND restaurant_id = :restaurant_id"),
        {"invoice_id": invoice_id, "restaurant_id": restaurant_id},
    )
    invoice = invoice_result.mappings().first()
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    lines_result = await session.execute(
        text(
            "SELECT id, item_id, quantity, unit_cost, line_total, currency "
            "FROM invoice_items WHERE invoice_id = :invoice_id ORDER BY id"
        ),
        {"invoice_id": invoice_id},
    )
    lines = [dict(row._mapping) for row in lines_result]
    subtotal = sum((Decimal(str(line["line_total"])) for line in lines), Decimal("0"))
    return {
        "accounting_system": "supported_accounting_export_v1",
        "invoice": dict(invoice),
        "lines": lines,
        "computed_subtotal": subtotal,
        "tax": Decimal(str(invoice["tax"])),
        "total": Decimal(str(invoice["total"])),
    }
