from collections import defaultdict
from datetime import date
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.accounting.common import get_supplier, row_dict, scalar_dict
from app.services.accounting.invoice_service import _paid_amount, unexpected_price_increases
from app.services.accounting.models import (
    AccountingExport,
    BillPayment,
    Invoice,
    InvoiceItem,
    Item,
    ItemCost,
    ItemStock,
    PurchaseOrder,
    PurchaseOrderItem,
    Restaurant,
    Supplier,
    SupplierContract,
    SupplierContractItem,
)


async def create_purchase_order(
    session: AsyncSession, payload, *, restaurant_id: int
) -> dict:
    if await session.get(Restaurant, restaurant_id) is None:
        raise HTTPException(404, "Restaurant not found")
    await get_supplier(session, payload.supplier_id)
    item_ids = {line.item_id for line in payload.lines}
    for item_id in item_ids:
        if await session.get(Item, item_id) is None:
            raise HTTPException(404, "One or more items not found")
    order = PurchaseOrder(
        restaurant_id=restaurant_id,
        supplier_id=payload.supplier_id,
        supplier_contract_id=payload.supplier_contract_id,
        order_number=payload.order_number,
        status="submitted" if payload.integration_source else "draft",
        order_date=date.today(),
        expected_date=payload.expected_date,
        notes=payload.notes,
    )
    session.add(order)
    await session.flush()
    for line in payload.lines:
        session.add(PurchaseOrderItem(
            purchase_order_id=order.id,
            item_id=line.item_id,
            quantity_ordered=line.quantity_ordered,
            ordered_unit_cost=line.ordered_unit_cost,
        ))
    await session.commit()
    result = await get_purchase_order(session, order.id)
    result["integration_source"] = payload.integration_source
    return result


async def get_purchase_order(
    session: AsyncSession, order_id: int, restaurant_id: int | None = None
) -> dict:
    query = select(PurchaseOrder).where(PurchaseOrder.id == order_id)
    if restaurant_id is not None:
        query = query.where(PurchaseOrder.restaurant_id == restaurant_id)
    order = await session.scalar(query)
    if order is None:
        raise HTTPException(404, "Purchase order not found")
    lines = (await session.scalars(select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == order_id))).all()
    item_names = {}
    if lines:
        items = (await session.scalars(select(Item).where(Item.id.in_({line.item_id for line in lines})))).all()
        item_names = {item.id: item.name for item in items}
    return {
        "purchase_order": scalar_dict(order),
        "lines": [
            {**scalar_dict(line), "item_name": item_names.get(line.item_id), "line_total": line.quantity_ordered * line.ordered_unit_cost}
            for line in lines
        ],
    }


async def list_purchase_orders(session: AsyncSession, restaurant_id: int) -> list[dict]:
    orders = (await session.scalars(select(PurchaseOrder).where(PurchaseOrder.restaurant_id == restaurant_id).order_by(PurchaseOrder.order_date.desc()))).all()
    return [await get_purchase_order(session, order.id) for order in orders]


async def order_guide(
    session: AsyncSession,
    restaurant_id: int,
    supplier_id: int | None = None,
    category: str | None = None,
    storage_location: str | None = None,
    below_par_only: bool = False,
) -> list[dict]:
    query = (
        select(ItemStock, Item)
        .join(Item, Item.id == ItemStock.item_id)
        .where(ItemStock.restaurant_id == restaurant_id, Item.active)
        .order_by(Item.name)
    )
    if category:
        query = query.where(func.lower(Item.category) == category.lower())
    if supplier_id:
        mapped_ids = (
            select(SupplierContractItem.item_id)
            .join(SupplierContract, SupplierContract.id == SupplierContractItem.supplier_contract_id)
            .where(
                SupplierContract.restaurant_id == restaurant_id,
                SupplierContract.supplier_id == supplier_id,
                SupplierContract.status == "active",
            )
        )
        query = query.where(ItemStock.item_id.in_(mapped_ids))
    rows = await session.execute(query)
    result = []
    for stock, item in rows:
        location = stock.location or "Unassigned"
        if storage_location and location.lower() != storage_location.lower():
            continue
        suggested = max(stock.par_quantity - stock.quantity, Decimal("0"))
        if below_par_only and suggested <= 0:
            continue
        result.append({
            "item_id": item.id,
            "item_name": item.name,
            "item_category": item.category,
            "base_unit": item.base_unit,
            "on_hand": stock.quantity,
            "par_level": stock.par_quantity,
            "suggested_order": suggested,
            "storage_location": location,
        })
    return result


async def shared_order_guide(
    session: AsyncSession, item_name: str | None = None, *, restaurant_id: int
) -> list[dict]:
    query = (
        select(
            ItemStock.item_id,
            Item.name,
            func.sum(ItemStock.quantity).label("total_on_hand"),
            func.sum(ItemStock.par_quantity).label("total_par"),
            func.count(ItemStock.restaurant_id.distinct()).label("outlet_count"),
        )
        .join(Item, Item.id == ItemStock.item_id)
        .where(ItemStock.restaurant_id == restaurant_id)
        .group_by(ItemStock.item_id, Item.name)
        .order_by(Item.name)
    )
    if item_name:
        query = query.where(func.lower(Item.name).like(f"%{item_name.lower()}%"))
    result = []
    for row in await session.execute(query):
        data = row_dict(row)
        data["shared_suggested_order"] = max(data["total_par"] - data["total_on_hand"], Decimal("0"))
        result.append(data)
    return result


async def vendor_product_history(
    session: AsyncSession,
    restaurant_id: int,
    supplier_id: int | None = None,
    item_id: int | None = None,
) -> list[dict]:
    query = (
        select(
            Invoice.invoice_date,
            Invoice.invoice_number,
            Invoice.supplier_id,
            Supplier.name.label("supplier_name"),
            InvoiceItem.item_id,
            Item.name.label("item_name"),
            InvoiceItem.quantity,
            InvoiceItem.unit_cost,
            InvoiceItem.line_total,
        )
        .join(Invoice, Invoice.id == InvoiceItem.invoice_id)
        .join(Item, Item.id == InvoiceItem.item_id)
        .join(Supplier, Supplier.id == Invoice.supplier_id)
        .where(Invoice.restaurant_id == restaurant_id)
        .order_by(Invoice.invoice_date.desc(), Item.name)
    )
    if supplier_id:
        query = query.where(Invoice.supplier_id == supplier_id)
    if item_id:
        query = query.where(InvoiceItem.item_id == item_id)
    return [row_dict(row) for row in await session.execute(query)]


async def purchase_analysis(session: AsyncSession, restaurant_id: int) -> dict:
    invoices = (await session.scalars(select(Invoice).where(Invoice.restaurant_id == restaurant_id))).all()
    invoice_ids = [invoice.id for invoice in invoices]
    lines = (
        (await session.scalars(select(InvoiceItem).where(InvoiceItem.invoice_id.in_(invoice_ids)))).all()
        if invoice_ids
        else []
    )
    items = {item.id: item for item in (await session.scalars(select(Item))).all()}
    category_spend = defaultdict(Decimal)
    for line in lines:
        category_spend[items.get(line.item_id).category if items.get(line.item_id) else "Uncategorized"] += line.line_total
    supplier_spend = defaultdict(Decimal)
    for invoice in invoices:
        supplier_spend[invoice.supplier_id] += invoice.subtotal
    supplier_names = {supplier.id: supplier.name for supplier in (await session.scalars(select(Supplier))).all()}
    return {
        "invoice_count": len(invoices),
        "total_spend": sum(invoice.subtotal for invoice in invoices),
        "category_spend": dict(category_spend),
        "supplier_spend": [
            {"supplier_id": supplier_id, "supplier_name": supplier_names.get(supplier_id), "spend": spend}
            for supplier_id, spend in sorted(supplier_spend.items(), key=lambda pair: pair[1], reverse=True)
        ],
        "price_increase_alerts": await unexpected_price_increases(
            session, restaurant_id=restaurant_id
        ),
    }


async def export_purchase_order(
    session: AsyncSession, order_id: int, payload, *, restaurant_id: int
) -> dict:
    order = await get_purchase_order(session, order_id, restaurant_id)
    export = AccountingExport(
        purchase_order_id=order_id,
        target=payload.target,
        external_id=payload.external_id,
        status="exported",
        request_data=payload.request_data or {"purchase_order_id": order_id},
        response_data={"accepted": True},
    )
    session.add(export)
    await session.commit()
    await session.refresh(export)
    return {"integration": scalar_dict(export), "purchase_order": order}


async def create_bill_payment(
    session: AsyncSession, payload, *, restaurant_id: int
) -> dict:
    if await session.get(Restaurant, restaurant_id) is None:
        raise HTTPException(404, "Restaurant not found")
    invoice = await session.scalar(
        select(Invoice).where(
            Invoice.id == payload.invoice_id,
            Invoice.restaurant_id == restaurant_id,
        )
    )
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    paid = await _paid_amount(session, invoice)
    balance = invoice.total - paid
    if payload.amount > balance:
        raise HTTPException(409, f"Payment exceeds remaining balance of {balance}")
    payment = BillPayment(
        restaurant_id=restaurant_id,
        invoice_id=invoice.id,
        amount=payload.amount,
        currency=payload.currency,
        status="paid" if payload.mark_paid else "scheduled",
        payment_method=payload.payment_method,
        reference=payload.reference,
        scheduled_for=payload.scheduled_for,
        paid_at=payload.scheduled_for if payload.mark_paid and payload.scheduled_for else None,
    )
    session.add(payment)
    await session.commit()
    await session.refresh(payment)
    return {
        "payment": scalar_dict(payment, exclude=()),
        "invoice_total": invoice.total,
        "paid_amount": await _paid_amount(session, invoice),
        "balance": invoice.total - await _paid_amount(session, invoice),
    }


async def list_bill_payments(session: AsyncSession, restaurant_id: int, invoice_id: int | None = None) -> list[dict]:
    query = select(BillPayment).where(BillPayment.restaurant_id == restaurant_id).order_by(BillPayment.created_at.desc())
    if invoice_id:
        query = query.where(BillPayment.invoice_id == invoice_id)
    return [scalar_dict(payment, exclude=()) for payment in (await session.scalars(query)).all()]
