from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.accounting.models import Item, ItemCost, ItemStock, ItemTransaction
from app.services.inventory import repo
from app.services.inventory.models import (
    ChecklistResult,
    ChecklistRun,
    ChecklistTemplate,
    ChecklistTemplateItem,
    CorrectiveAction,
    Equipment,
    EquipmentContract,
    EquipmentMaintenanceSchedule,
    EquipmentTemperatureLog,
    EquipmentWorkOrder,
    InventoryCount,
    InventoryCountLine,
)

SEED = [
    {"name": "Chicken Breast", "category": "Protein", "location": "Walk-in cooler", "quantity": 12, "unit": "lb", "conversion": "1 case = 40 lb", "unit_cost": 6.2, "cost_source": "INV-8841", "par_level": 40, "par_unit": "lb"},
    {"name": "Red Snapper Fillet", "category": "Seafood", "location": "Walk-in cooler", "quantity": 8, "unit": "lb", "conversion": "1 case = 20 lb", "unit_cost": 13.0, "cost_source": "INV-8841", "par_level": 25, "par_unit": "lb"},
    {"name": "Roma Tomato", "category": "Produce", "location": "Walk-in cooler", "quantity": 34, "unit": "lb", "conversion": "1 case = 25 lb", "unit_cost": 3.68, "cost_source": "INV-8838", "par_level": 50, "par_unit": "lb"},
    {"name": "Heavy Cream", "category": "Dairy", "location": "Walk-in cooler", "quantity": 4, "unit": "qt", "conversion": "1 case = 12 qt", "unit_cost": 3.95, "cost_source": "INV-8835", "par_level": 12, "par_unit": "qt"},
    {"name": "Espresso Beans", "category": "Beverage", "location": "Bar", "quantity": 6.5, "unit": "kg", "conversion": "1 case = 6 kg", "unit_cost": 14.8, "cost_source": "INV-8829", "par_level": 8, "par_unit": "kg"},
]


async def _latest_costs(
    session: AsyncSession, restaurant_id: int
) -> dict[tuple[int, int], ItemCost]:
    rows = (
        await session.scalars(
            select(ItemCost)
            .where(ItemCost.restaurant_id == restaurant_id)
            .order_by(ItemCost.effective_at.desc(), ItemCost.id.desc())
        )
    ).all()
    costs: dict[tuple[int, int], ItemCost] = {}
    for row in rows:
        costs.setdefault((row.restaurant_id, row.item_id), row)
    return costs


async def _get_stock_item(
    session: AsyncSession,
    item_id: int,
    restaurant_id: int,
) -> tuple[ItemStock, Item, ItemCost | None]:
    query = (
        select(ItemStock, Item)
        .join(Item, Item.id == ItemStock.item_id)
        .where(Item.id == item_id)
    )
    query = query.where(ItemStock.restaurant_id == restaurant_id)
    row = (await session.execute(query)).first()
    if row is None:
        raise KeyError("Inventory item")
    stock, item = row
    cost = await session.scalar(
        select(ItemCost)
        .where(
            ItemCost.restaurant_id == stock.restaurant_id,
            ItemCost.item_id == item.id,
        )
        .order_by(ItemCost.effective_at.desc(), ItemCost.id.desc())
        .limit(1)
    )
    return stock, item, cost


async def _item_dict_from_row(
    stock: ItemStock,
    item: Item,
    cost: ItemCost | None,
) -> dict[str, Any]:
    quantity = float(stock.quantity)
    par_level = float(stock.par_quantity)
    unit_cost = float(cost.unit_cost) if cost else 0.0
    return {
        "id": item.id,
        "stock_id": stock.id,
        "name": item.name,
        "category": item.category,
        "location": stock.location,
        "quantity": quantity,
        "unit": item.base_unit,
        "conversion": stock.conversion,
        "unit_cost": unit_cost,
        "cost_source": cost.source if cost else "",
        "par_level": par_level,
        "par_unit": stock.par_unit,
        "desired_level": float(stock.desired_level),
        "opening_quantity": float(stock.opening_quantity),
        "yield_factor": float(stock.yield_factor),
        "active": item.active,
        "restaurant_id": stock.restaurant_id,
        "stock_value": quantity * unit_cost,
        "below_par": bool(par_level and quantity < par_level),
    }


async def _item_dict(
    session: AsyncSession, item_id: int, restaurant_id: int
) -> dict[str, Any]:
    stock, item, cost = await _get_stock_item(session, item_id, restaurant_id)
    return await _item_dict_from_row(stock, item, cost)


async def list_items(session: AsyncSession, restaurant_id: int) -> list[dict[str, Any]]:
    query = (
        select(ItemStock, Item)
        .join(Item, Item.id == ItemStock.item_id)
        .order_by(Item.name)
    )
    query = query.where(ItemStock.restaurant_id == restaurant_id)
    rows = (
        await session.execute(
            query
        )
    ).all()
    costs = await _latest_costs(session, restaurant_id)
    return [
        await _item_dict_from_row(stock, item, costs.get((stock.restaurant_id, item.id)))
        for stock, item in rows
    ]


async def get_stock_items(
    session: AsyncSession,
    restaurant_id: int,
    below_par_only: bool = False,
) -> list[dict[str, Any]]:
    items = await list_items(session, restaurant_id)
    if below_par_only:
        items = [item for item in items if item["quantity"] < item["par_level"]]
    return sorted(items, key=lambda item: (item["quantity"] / item["par_level"]) if item["par_level"] else 0)


async def create_stock_item(
    session: AsyncSession, data: dict, restaurant_id: int
) -> dict[str, Any]:
    item = await session.scalar(select(Item).where(Item.name == data["name"]))
    if item is None:
        item = Item(
            name=data["name"],
            category=data.get("category", "Uncategorized"),
            base_unit=data.get("unit", "ea"),
            active=True,
        )
        session.add(item)
        await session.flush()
    elif not item.active:
        item.active = True

    session.add(ItemStock(
        restaurant_id=restaurant_id,
        item_id=item.id,
        quantity=data.get("quantity", 0),
        par_quantity=data.get("par_level", 0),
        par_unit=data.get("par_unit", ""),
        location=data.get("location", "Main kitchen"),
        conversion=data.get("conversion", ""),
        desired_level=data.get("desired_level", 0),
        opening_quantity=data.get("opening_quantity", data.get("quantity", 0)),
        yield_factor=data.get("yield_factor", 1),
    ))
    if float(data.get("unit_cost", 0)) > 0:
        session.add(ItemCost(
            restaurant_id=restaurant_id,
            item_id=item.id,
            unit_cost=data["unit_cost"],
            source=data.get("cost_source", ""),
        ))
    await session.commit()
    return await _item_dict(session, item.id, restaurant_id)


async def update_stock_item(
    session: AsyncSession,
    item_id: int,
    changes: dict[str, Any],
    restaurant_id: int,
) -> dict[str, Any]:
    stock, item, _ = await _get_stock_item(session, item_id, restaurant_id)
    allowed = {
        "name", "category", "location", "unit", "conversion", "unit_cost", "cost_source",
        "par_level", "par_unit", "desired_level", "opening_quantity", "yield_factor", "active",
    }
    for key, value in changes.items():
        if key in allowed:
            if key == "name":
                item.name = value
            elif key == "category":
                item.category = value
            elif key == "unit":
                item.base_unit = value
            elif key == "active":
                item.active = value
            elif key == "par_level":
                stock.par_quantity = value
            elif key == "unit_cost":
                session.add(ItemCost(
                    restaurant_id=stock.restaurant_id,
                    item_id=item.id,
                    unit_cost=value,
                    source=changes.get("cost_source", ""),
                ))
            else:
                setattr(stock, key, value)
    await session.commit()
    return await _item_dict(session, item.id, restaurant_id)


async def create_count_sheet(
    session: AsyncSession, data: dict[str, Any], restaurant_id: int
) -> dict[str, Any]:
    lines = data.pop("lines", [])
    count = InventoryCount(
        restaurant_id=restaurant_id,
        count_number=f"SHEET-{datetime.now(timezone.utc).timestamp():.0f}-{uuid.uuid4().hex[:8]}",
        status="draft",
        sheet_name=data["sheet_name"],
        created_by=data.get("created_by", ""),
        notes=data.get("notes", ""),
    )
    session.add(count)
    await session.flush()
    for line_data in lines:
        stock, _, _ = await _get_stock_item(
            session, line_data["inventory_item_id"], restaurant_id
        )
        line = InventoryCountLine(
            inventory_count_id=count.id,
            item_id=stock.item_id,
            system_quantity=stock.quantity,
            counted_quantity=line_data.get("counted_quantity"),
        )
        session.add(line)
    await session.commit()
    return await get_stock_count(session, count.id)


async def submit_count_sheet(session: AsyncSession, count_id: int, data: dict[str, Any]) -> dict[str, Any]:
    count = await session.get(InventoryCount, count_id)
    if count is None:
        raise KeyError("Stock count")
    if count.status != "draft":
        raise ValueError("Count sheet has already been submitted")

    submitted = {line["inventory_item_id"]: line for line in data.get("lines", [])}
    existing_lines = (
        await session.scalars(
            select(InventoryCountLine).where(InventoryCountLine.inventory_count_id == count_id)
        )
    ).all()
    counted_at = _aware(data.get("counted_at") or datetime.now(timezone.utc))
    adjustments: list[dict[str, Any]] = []

    for line in existing_lines:
        input_line = submitted.get(line.item_id)
        raw_counted = input_line.get("counted_quantity") if input_line else line.counted_quantity
        if raw_counted is None:
            continue
        counted = float(raw_counted)
        expected = float(line.system_quantity)
        stock, _, _ = await _get_stock_item(session, line.item_id, count.restaurant_id)
        line.counted_quantity = counted
        stock.quantity = max(0, counted)
        if counted != expected:
            transaction = ItemTransaction(
                restaurant_id=stock.restaurant_id,
                item_id=stock.item_id,
                transaction_type="count_adjustment",
                quantity_delta=counted - expected,
                reason=f"Stock count {count.sheet_name}",
                reference=str(count.id),
                occurred_at=counted_at,
            )
            session.add(transaction)
            await session.flush()
            line.item_transaction_id = transaction.id
            adjustments.append(
                await _item_dict(session, stock.item_id, stock.restaurant_id)
            )

    count.status = "submitted"
    count.counted_at = counted_at
    count.created_by = data.get("counted_by", count.created_by)
    count.notes = data.get("notes", count.notes)
    await session.commit()
    return await get_stock_count(session, count_id)


async def get_stock_count(session: AsyncSession, count_id: int) -> dict[str, Any]:
    count = await session.get(InventoryCount, count_id)
    if count is None:
        raise KeyError("Stock count")
    lines = (
        await session.scalars(
            select(InventoryCountLine).where(InventoryCountLine.inventory_count_id == count_id)
        )
    ).all()
    line_outputs = []
    for line in lines:
        item = await _item_dict(session, line.item_id, count.restaurant_id)
        expected = float(line.system_quantity)
        counted = float(line.counted_quantity or 0)
        line_outputs.append({
            **await serialize(session, line),
            "inventory_item_id": line.item_id,
            "item_name": item["name"],
            "unit": item["unit"],
            "variance": counted - expected,
                "variance_value": (counted - expected) * item["unit_cost"],
        })
    return {**await serialize(session, count), "lines": line_outputs}


async def list_stock_counts(session: AsyncSession, restaurant_id: int) -> list[dict[str, Any]]:
    query = select(InventoryCount).where(InventoryCount.restaurant_id == restaurant_id)
    rows = (await session.scalars(query.order_by(InventoryCount.created_at.desc()))).all()
    return [await get_stock_count(session, row.id) for row in rows]


async def record_stock_movement(
    session: AsyncSession, data: dict[str, Any], restaurant_id: int
) -> dict[str, Any]:
    stock, _, current_cost = await _get_stock_item(
        session, data["inventory_item_id"], restaurant_id
    )
    movement_type = data["transaction_type"]
    quantity = float(data["quantity_delta"])
    if movement_type in {"purchase", "return"} and quantity <= 0:
        raise ValueError(f"{movement_type} requires a positive quantity")
    if movement_type in {"sale_usage", "waste"} and quantity >= 0:
        raise ValueError(f"{movement_type} requires a negative quantity")
    if movement_type not in {"purchase", "return", "sale_usage", "waste", "count_adjustment", "correction"}:
        raise ValueError("Unsupported stock transaction type")
    if quantity == 0:
        raise ValueError("Stock movement quantity cannot be zero")

    new_quantity = max(0, float(stock.quantity) + quantity)
    unit_cost = float(data.get("unit_cost") or (current_cost.unit_cost if current_cost else 0))
    if movement_type in {"purchase", "return"}:
        if unit_cost > 0:
            session.add(ItemCost(
                restaurant_id=stock.restaurant_id,
                item_id=stock.item_id,
                unit_cost=unit_cost,
                source=data.get("reference", ""),
            ))
    stock.quantity = new_quantity
    transaction = ItemTransaction(
        restaurant_id=stock.restaurant_id,
        item_id=stock.item_id,
        transaction_type=movement_type,
        quantity_delta=quantity,
        unit_cost=unit_cost,
        reason=data.get("reason", ""),
        reference=data.get("reference", ""),
        occurred_at=_aware(data.get("occurred_at") or datetime.now(timezone.utc)),
    )
    session.add(transaction)
    await session.commit()
    transaction_dict = await serialize(session, transaction)
    transaction_dict["inventory_item_id"] = transaction.item_id
    return {
        **transaction_dict,
        "item": await _item_dict(
            session, transaction.item_id, transaction.restaurant_id
        ),
    }


async def get_stock_movements(
    session: AsyncSession, item_id: int | None, restaurant_id: int
) -> list[dict[str, Any]]:
    query = select(ItemTransaction).where(ItemTransaction.restaurant_id == restaurant_id)
    if item_id:
        query = query.where(ItemTransaction.item_id == item_id)
    rows = (await session.scalars(query.order_by(ItemTransaction.occurred_at.desc()))).all()
    output = []
    for row in rows:
        row_dict = await serialize(session, row)
        row_dict["inventory_item_id"] = row.item_id
        output.append(row_dict)
    return output


async def get_stock_valuation(
    session: AsyncSession,
    restaurant_id: int,
    period_start: datetime | None = None,
    period_end: datetime | None = None,
) -> dict[str, Any]:
    items = await list_items(session, restaurant_id)
    rows: list[dict[str, Any]] = []
    total_opening = total_closing = total_change = 0.0
    for item in items:
        transactions = await repo.query(
            session,
            ItemTransaction,
            conditions=[
                ItemTransaction.item_id == item["id"],
                ItemTransaction.restaurant_id == restaurant_id,
            ],
            order_by=[ItemTransaction.occurred_at],
        )
        opening = item["quantity"]
        closing = item["quantity"]
        for transaction in transactions:
            delta = float(transaction.quantity_delta)
            if transaction.occurred_at is None:
                continue
            if period_start and _aware(transaction.occurred_at) < _aware(period_start):
                continue
            if period_end and _aware(transaction.occurred_at) > _aware(period_end):
                opening -= delta
                closing -= delta
        opening = max(0, opening)
        closing = max(0, closing)
        opening_value = opening * item["unit_cost"]
        closing_value = closing * item["unit_cost"]
        change = closing_value - opening_value
        total_opening += opening_value
        total_closing += closing_value
        total_change += change
        rows.append({**item, "opening_value": opening_value, "closing_value": closing_value, "value_change": change})
    return {
        "period_start": period_start,
        "period_end": period_end,
        "items": rows,
        "total_opening_value": total_opening,
        "total_closing_value": total_closing,
        "total_value_change": total_change,
    }


async def get_stock_variance(session: AsyncSession, restaurant_id: int) -> list[dict[str, Any]]:
    counts = (
        await session.scalars(
            select(InventoryCount)
            .where(InventoryCount.restaurant_id == restaurant_id)
            .order_by(InventoryCount.created_at.desc())
        )
    ).all()
    output = []
    for count in counts:
        detail = await get_stock_count(session, count.id)
        for line in detail["lines"]:
            if line["variance"]:
                output.append({**line, "stock_count_id": count.id, "sheet_name": count.sheet_name, "counted_at": count.counted_at})
    return output


async def compare_actual_and_theoretical_usage(
    session: AsyncSession,
    period_start: datetime,
    period_end: datetime,
    theoretical_lines: list[dict[str, Any]],
    restaurant_id: int,
) -> dict[str, Any]:
    rows = await repo.query(
        session,
        ItemTransaction,
        conditions=[
            ItemTransaction.restaurant_id == restaurant_id,
            ItemTransaction.occurred_at >= period_start,
            ItemTransaction.occurred_at <= period_end,
        ],
    )
    grouped: dict[int, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for row in rows:
        grouped[row.item_id][row.transaction_type] += float(row.quantity_delta)
    theoretical = {int(line["inventory_item_id"]): float(line["theoretical_quantity"]) for line in theoretical_lines}
    items = await list_items(session, restaurant_id)
    comparisons = []
    for item in items:
        totals = grouped.get(item["id"], {})
        actual_used = -totals.get("sale_usage", 0)
        waste = -totals.get("waste", 0)
        count_variance = totals.get("count_adjustment", 0)
        expected = theoretical.get(item["id"])
        comparison = {
            **item,
            "actual_usage": actual_used,
            "waste": waste,
            "count_variance": count_variance,
            "theoretical_usage": expected,
            "unexplained_usage": None if expected is None else max(0, actual_used + waste - expected),
            "variance_percent": None if expected is None else ((actual_used + waste - expected) / expected * 100 if expected else None),
            "usage_cost": (actual_used + waste) * item["unit_cost"],
            "waste_cost": waste * item["unit_cost"],
            "source": next((line.get("source", "POS") for line in theoretical_lines if line.get("inventory_item_id") == item["id"]), ""),
        }
        comparisons.append(comparison)
    return {"period_start": period_start, "period_end": period_end, "items": comparisons}


async def get_food_usage_report(
    session: AsyncSession,
    period_start: datetime,
    period_end: datetime,
    restaurant_id: int,
) -> dict[str, Any]:
    comparison = await compare_actual_and_theoretical_usage(
        session, period_start, period_end, [], restaurant_id
    )
    return {
        "period_start": period_start,
        "period_end": period_end,
        "total_usage_cost": sum(row["usage_cost"] for row in comparison["items"]),
        "total_waste_cost": sum(row["waste_cost"] for row in comparison["items"]),
        "items": comparison["items"],
    }


async def get_reorder_suggestions(session: AsyncSession, restaurant_id: int) -> list[dict[str, Any]]:
    items = await list_items(session, restaurant_id)
    suggestions = []
    for item in items:
        target = float(item["desired_level"] or item["par_level"])
        gap = target - item["quantity"]
        if gap <= 0:
            continue
        suggestions.append({
            "inventory_item_id": item["id"],
            "name": item["name"],
            "supplier_cost_source": item["cost_source"],
            "current_quantity": item["quantity"],
            "target_quantity": target,
            "suggested_quantity": gap,
            "unit": item["unit"],
            "estimated_cost": gap * item["unit_cost"],
        })
    return suggestions


async def get_inventory_analysis(session: AsyncSession, restaurant_id: int) -> dict[str, Any]:
    items = await list_items(session, restaurant_id)
    selected = items
    total_value = sum(item["quantity"] * item["unit_cost"] for item in selected)
    below_par = [item for item in selected if item["par_level"] and item["quantity"] < item["par_level"]]
    by_category: dict[str, float] = defaultdict(float)
    by_location: dict[str, float] = defaultdict(float)
    for item in selected:
        value = item["quantity"] * item["unit_cost"]
        by_category[item["category"]] += value
        by_location[item["location"]] += value
    return {
        "item_count": len(selected),
        "total_stock_value": total_value,
        "below_par": below_par,
        "value_by_category": dict(by_category),
        "value_by_location": dict(by_location),
        "reorder_suggestions": await get_reorder_suggestions(session, restaurant_id),
    }


async def serialize(session: AsyncSession, row: Any) -> dict[str, Any]:
    output: dict[str, Any] = {}
    for field in row.__table__.columns.keys():
        value = getattr(row, field)
        output[field] = float(value) if isinstance(value, Decimal) else value
    return output


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


async def create_checklist_template(
    session: AsyncSession, data: dict[str, Any], restaurant_id: int
) -> dict[str, Any]:
    items = data.pop("items", [])
    template = await repo.add(
        session, ChecklistTemplate(**data, restaurant_id=restaurant_id)
    )
    for position, item_data in enumerate(items):
        item_data.setdefault("position", position)
        session.add(ChecklistTemplateItem(template_id=template.id, **item_data))
    await session.commit()
    return await get_checklist_template(session, template.id)


async def get_checklist_template(session: AsyncSession, template_id: int) -> dict[str, Any]:
    template = await repo.require(session, ChecklistTemplate, template_id, "Checklist template")
    items = await repo.query(
        session,
        ChecklistTemplateItem,
        conditions=[ChecklistTemplateItem.template_id == template_id],
        order_by=[ChecklistTemplateItem.position],
    )
    return {**await serialize(session, template), "items": [await serialize(session, row) for row in items]}


async def list_checklist_templates(
    session: AsyncSession,
    *,
    template_type: str | None = None,
    outlet: str | None = None,
    department: str | None = None,
    shift: str | None = None,
    recurrence: str | None = None,
    restaurant_id: int,
) -> list[dict[str, Any]]:
    conditions = [ChecklistTemplate.restaurant_id == restaurant_id]
    if template_type:
        conditions.append(ChecklistTemplate.template_type == template_type)
    if outlet:
        conditions.append(ChecklistTemplate.outlet == outlet)
    if department:
        conditions.append(ChecklistTemplate.department == department)
    if shift:
        conditions.append(ChecklistTemplate.shift == shift)
    if recurrence:
        conditions.append(ChecklistTemplate.recurrence == recurrence)
    rows = await repo.query(session, ChecklistTemplate, conditions=conditions, order_by=[ChecklistTemplate.name])
    return [await get_checklist_template(session, row.id) for row in rows]


async def schedule_checklist_run(
    session: AsyncSession, data: dict[str, Any], restaurant_id: int
) -> dict[str, Any]:
    template = await repo.require(session, ChecklistTemplate, data["template_id"], "Checklist template")
    if template.restaurant_id != restaurant_id:
        raise KeyError("Checklist template")
    payload = dict(data)
    payload["restaurant_id"] = restaurant_id
    payload["scheduled_for"] = _aware(payload.get("scheduled_for") or datetime.now(timezone.utc))
    payload["due_at"] = _aware(payload["due_at"]) if payload.get("due_at") else payload["scheduled_for"] + timedelta(minutes=template.reminder_minutes)
    for field in ("outlet", "department", "shift", "assigned_role", "assigned_employee"):
        payload.setdefault(field, getattr(template, field))
    run = await repo.add(session, ChecklistRun(**payload))
    return await _run_dict(session, run)


async def submit_checklist_result(session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
    run = await repo.require(session, ChecklistRun, data["checklist_run_id"], "Checklist run")
    item = await repo.require(session, ChecklistTemplateItem, data["template_item_id"], "Checklist item")
    if item.template_id != run.template_id:
        raise ValueError("Checklist item does not belong to this run")
    passed = data.get("passed")
    value = data.get("value", "")
    if item.item_type == "temperature":
        try:
            temperature = float(value)
        except ValueError as exc:
            raise ValueError("Temperature check requires a numeric value") from exc
        minimum = float(item.minimum_temperature) if item.minimum_temperature is not None else None
        maximum = float(item.maximum_temperature) if item.maximum_temperature is not None else None
        if (minimum is not None and temperature < minimum) or (maximum is not None and temperature > maximum):
            passed = False
        else:
            passed = True
    if item.requires_photo and not data.get("photo_evidence_url"):
        passed = False
    elif passed is None and data.get("photo_evidence_url") and data.get("ai_verification") is not None:
        passed = bool(data["ai_verification"])
    verification_status = "not_required"
    if data.get("photo_evidence_url"):
        verification_status = "ai_verified" if data.get("ai_verification") else "review_required"
    elif item.requires_photo:
        verification_status = "missing"

    result = ChecklistResult(
        checklist_run_id=run.id,
        template_item_id=item.id,
        passed=passed,
        value=value,
        photo_evidence_url=data.get("photo_evidence_url", ""),
        verification_status=verification_status,
        verification_notes=data.get("verification_notes", ""),
        notes=data.get("notes", ""),
        completed_at=_aware(data.get("completed_at") or datetime.now(timezone.utc)),
        completed_by=data.get("completed_by", ""),
    )
    await repo.add(session, result)
    if run.status in {"scheduled", "in_progress"}:
        run.status = "in_progress"
        run.started_at = run.started_at or result.completed_at
        await session.commit()
        await session.refresh(run)
    return await serialize(session, result)


async def close_checklist_run(session: AsyncSession, run_id: int) -> dict[str, Any]:
    run = await repo.require(session, ChecklistRun, run_id, "Checklist run")
    template_items = await repo.query(session, ChecklistTemplateItem, conditions=[ChecklistTemplateItem.template_id == run.template_id])
    results = await repo.query(session, ChecklistResult, conditions=[ChecklistResult.checklist_run_id == run_id])
    if len(results) < len(template_items):
        raise ValueError("All checklist items must be submitted before closing")
    scored = [result for result in results if result.passed is not None]
    passed = sum(1 for result in scored if result.passed)
    run.audit_score = passed / len(scored) * 100 if scored else None
    run.status = "completed"
    run.completed_at = run.completed_at or datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(run)
    return await get_checklist_run(session, run_id)


async def get_checklist_run(session: AsyncSession, run_id: int) -> dict[str, Any]:
    run = await repo.require(session, ChecklistRun, run_id, "Checklist run")
    results = await repo.query(session, ChecklistResult, conditions=[ChecklistResult.checklist_run_id == run_id])
    actions = await repo.query(session, CorrectiveAction, conditions=[CorrectiveAction.checklist_run_id == run_id])
    return {
        **await _run_dict(session, run),
        "results": [await serialize(session, row) for row in results],
        "corrective_actions": [await serialize(session, row) for row in actions],
    }


async def list_checklist_runs(
    session: AsyncSession,
    *,
    status: str | None = None,
    outlet: str | None = None,
    department: str | None = None,
    assigned_employee: str | None = None,
    restaurant_id: int,
) -> list[dict[str, Any]]:
    conditions = [ChecklistRun.restaurant_id == restaurant_id]
    if status:
        conditions.append(ChecklistRun.status == status)
    if outlet:
        conditions.append(ChecklistRun.outlet == outlet)
    if department:
        conditions.append(ChecklistRun.department == department)
    if assigned_employee:
        conditions.append(ChecklistRun.assigned_employee == assigned_employee)
    rows = await repo.query(session, ChecklistRun, conditions=conditions, order_by=[ChecklistRun.scheduled_for.desc()])
    return [await _run_dict(session, row) for row in rows]


async def get_checklist_alerts(session: AsyncSession, restaurant_id: int) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    runs = await repo.query(
        session,
        ChecklistRun,
        conditions=[
            ChecklistRun.restaurant_id == restaurant_id,
            ChecklistRun.status.in_(("scheduled", "in_progress")),
        ],
    )
    tenant_run_ids = select(ChecklistRun.id).where(ChecklistRun.restaurant_id == restaurant_id)
    actions = await repo.query(
        session,
        CorrectiveAction,
        conditions=[
            CorrectiveAction.checklist_run_id.in_(tenant_run_ids),
            CorrectiveAction.status.in_(("open", "escalated", "in_progress")),
        ],
    )
    overdue_runs = []
    escalations = []
    for run in runs:
        template = await repo.require(session, ChecklistTemplate, run.template_id, "Checklist template")
        run_due_at = _aware(run.due_at) if run.due_at else None
        if run_due_at and run_due_at < now:
            overdue_runs.append(await _run_dict(session, run))
        if run_due_at and template.escalation_minutes and run_due_at.timestamp() + template.escalation_minutes * 60 < now.timestamp():
            escalations.append(await _run_dict(session, run))
    overdue_actions = []
    action_escalations = []
    for action in actions:
        action_due_at = _aware(action.due_at) if action.due_at else None
        if action_due_at and action_due_at < now:
            overdue_actions.append(await serialize(session, action))
        if action_due_at and action.escalation_level == 0 and action_due_at < now:
            action.escalation_level = 1
            action.status = "escalated"
            action_escalations.append(await serialize(session, action))
    await session.commit()
    return {
        "generated_at": now,
        "overdue_runs": overdue_runs,
        "run_escalations": escalations,
        "overdue_actions": overdue_actions,
        "action_escalations": action_escalations,
    }


async def create_corrective_action(session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
    action = await repo.add(session, CorrectiveAction(**data))
    return await serialize(session, action)


async def update_corrective_action(session: AsyncSession, action_id: int, data: dict[str, Any]) -> dict[str, Any]:
    action = await repo.require(session, CorrectiveAction, action_id, "Corrective action")
    for key, value in data.items():
        if value is not None and hasattr(action, key):
            setattr(action, key, value)
    if data.get("status") in {"closed", "verified_closed"}:
        action.closed_at = action.closed_at or datetime.now(timezone.utc)
        action.closed_by = data.get("closed_by", action.closed_by)
    await session.commit()
    await session.refresh(action)
    return await serialize(session, action)


async def confirm_corrective_action_closed(session: AsyncSession, action_id: int, closed_by: str) -> dict[str, Any]:
    action = await repo.require(session, CorrectiveAction, action_id, "Corrective action")
    if action.status != "closed":
        raise ValueError("Action must be closed before closure confirmation")
    action.status = "verified_closed"
    action.closed_at = action.closed_at or datetime.now(timezone.utc)
    action.closed_by = closed_by
    await session.commit()
    await session.refresh(action)
    return await serialize(session, action)


async def get_audit_history(
    session: AsyncSession, restaurant_id: int, outlet: str | None = None
) -> list[dict[str, Any]]:
    conditions = [
        ChecklistRun.restaurant_id == restaurant_id,
        ChecklistRun.status == "completed",
    ]
    if outlet:
        conditions.append(ChecklistRun.outlet == outlet)
    runs = await repo.query(session, ChecklistRun, conditions=conditions, order_by=[ChecklistRun.completed_at.desc()])
    return [await get_checklist_run(session, run.id) for run in runs]


async def compare_audit_outlets(
    session: AsyncSession, restaurant_id: int
) -> list[dict[str, Any]]:
    runs = await repo.query(
        session,
        ChecklistRun,
        conditions=[
            ChecklistRun.restaurant_id == restaurant_id,
            ChecklistRun.status == "completed",
        ],
    )
    grouped: dict[str, list[float]] = defaultdict(list)
    for run in runs:
        if run.audit_score is not None:
            grouped[run.outlet].append(float(run.audit_score))
    return [{"outlet": outlet, "average_score": sum(scores) / len(scores), "audit_count": len(scores)} for outlet, scores in grouped.items()]


async def get_recurring_failures(
    session: AsyncSession, restaurant_id: int, minimum_count: int = 2
) -> list[dict[str, Any]]:
    tenant_run_ids = select(ChecklistRun.id).where(
        ChecklistRun.restaurant_id == restaurant_id
    )
    results = await repo.query(
        session,
        ChecklistResult,
        conditions=[
            ChecklistResult.checklist_run_id.in_(tenant_run_ids),
            ChecklistResult.passed.is_(False),
        ],
    )
    grouped: dict[int, dict[str, Any]] = defaultdict(lambda: {"count": 0, "run_ids": set()})
    for result in results:
        grouped[result.template_item_id]["count"] += 1
        grouped[result.template_item_id]["run_ids"].add(result.checklist_run_id)
    output = []
    for item_id, summary in grouped.items():
        if summary["count"] < minimum_count:
            continue
        item = await repo.require(session, ChecklistTemplateItem, item_id, "Checklist item")
        output.append({**await serialize(session, item), "failure_count": summary["count"], "run_ids": sorted(summary["run_ids"])})
    return output


async def get_training_recommendations(
    session: AsyncSession, restaurant_id: int
) -> list[dict[str, Any]]:
    failures = await get_recurring_failures(
        session, restaurant_id, minimum_count=1
    )
    return sorted(failures, key=lambda row: row["failure_count"], reverse=True)


async def _run_dict(session: AsyncSession, run: ChecklistRun) -> dict[str, Any]:
    template = await repo.require(session, ChecklistTemplate, run.template_id, "Checklist template")
    now = datetime.now(timezone.utc)
    due_at = _aware(run.due_at) if run.due_at else None
    overdue = bool(due_at and due_at < now and run.status in {"scheduled", "in_progress"})
    return {
        **await serialize(session, run),
        "template_name": template.name,
        "template_type": template.template_type,
        "recurrence": template.recurrence,
        "sop_url": template.sop_url,
        "overdue": overdue,
        "requires_escalation": overdue and bool(template.escalation_minutes and due_at and due_at.timestamp() + template.escalation_minutes * 60 < now.timestamp()),
    }


async def register_equipment(
    session: AsyncSession, data: dict[str, Any], restaurant_id: int
) -> dict[str, Any]:
    equipment = await repo.add(
        session, Equipment(**data, restaurant_id=restaurant_id)
    )
    return await equipment_overview(session, equipment.id)


async def update_equipment(session: AsyncSession, equipment_id: int, changes: dict[str, Any]) -> dict[str, Any]:
    equipment = await repo.require(session, Equipment, equipment_id, "Equipment")
    allowed = {
        "name", "asset_tag", "category", "outlet", "location", "serial_number", "status",
        "sensor_id", "minimum_temperature", "maximum_temperature", "temperature_unit", "active",
    }
    for key, value in changes.items():
        if key in allowed:
            setattr(equipment, key, value)
    await session.commit()
    await session.refresh(equipment)
    return await equipment_overview(session, equipment_id)


async def list_equipment(
    session: AsyncSession,
    *,
    outlet: str | None = None,
    category: str | None = None,
    status: str | None = None,
    restaurant_id: int,
) -> list[dict[str, Any]]:
    conditions = [Equipment.restaurant_id == restaurant_id]
    if outlet:
        conditions.append(Equipment.outlet == outlet)
    if category:
        conditions.append(Equipment.category == category)
    if status:
        conditions.append(Equipment.status == status)
    rows = await repo.query(session, Equipment, conditions=conditions, order_by=[Equipment.name])
    return [await equipment_overview(session, row.id) for row in rows]


async def add_equipment_contract(session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
    await repo.require(session, Equipment, data["equipment_id"], "Equipment")
    contract = await repo.add(session, EquipmentContract(**data))
    return await serialize(session, contract)


async def list_equipment_contracts(session: AsyncSession, equipment_id: int) -> list[dict[str, Any]]:
    rows = await repo.query(session, EquipmentContract, conditions=[EquipmentContract.equipment_id == equipment_id])
    return [await serialize(session, row) for row in rows]


async def record_equipment_temperature(session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
    equipment = await repo.require(session, Equipment, data["equipment_id"], "Equipment")
    unit = data.get("temperature_unit") or equipment.temperature_unit
    minimum = float(equipment.minimum_temperature) if equipment.minimum_temperature is not None else None
    maximum = float(equipment.maximum_temperature) if equipment.maximum_temperature is not None else None
    out_of_range = (minimum is not None and data["temperature"] < minimum) or (maximum is not None and data["temperature"] > maximum)
    log = EquipmentTemperatureLog(
        equipment_id=equipment.id,
        temperature=data["temperature"],
        temperature_unit=unit,
        status="out_of_range" if out_of_range else "normal",
        source=data.get("source", "sensor"),
        recorded_at=_aware(data.get("recorded_at") or datetime.now(timezone.utc)),
        acknowledged_by=data.get("acknowledged_by", ""),
    )
    await repo.add(session, log)
    work_order = None
    if out_of_range:
        work_order = await create_work_order(session, {
            "equipment_id": equipment.id,
            "work_type": "repair",
            "issue": f"Temperature {data['temperature']}{unit} outside {minimum}-{maximum}{unit}",
            "fault_code": "TEMP_OUT_OF_RANGE",
            "priority": "high",
            "reported_by": data.get("source", "sensor"),
            "due_at": datetime.now(timezone.utc),
        })
    return {"log": await serialize(session, log), "work_order": work_order}


async def list_temperature_logs(session: AsyncSession, equipment_id: int) -> list[dict[str, Any]]:
    rows = await repo.query(
        session,
        EquipmentTemperatureLog,
        conditions=[EquipmentTemperatureLog.equipment_id == equipment_id],
        order_by=[EquipmentTemperatureLog.recorded_at.desc()],
    )
    return [await serialize(session, row) for row in rows]


async def create_maintenance_schedule(session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
    await repo.require(session, Equipment, data["equipment_id"], "Equipment")
    return await serialize(session, await repo.add(session, EquipmentMaintenanceSchedule(**data)))


async def list_maintenance_schedules(session: AsyncSession, equipment_id: int | None = None) -> list[dict[str, Any]]:
    conditions = [EquipmentMaintenanceSchedule.equipment_id == equipment_id] if equipment_id else []
    rows = await repo.query(
        session,
        EquipmentMaintenanceSchedule,
        conditions=conditions,
        order_by=[EquipmentMaintenanceSchedule.next_due_at],
    )
    now = datetime.now(timezone.utc)
    return [{**await serialize(session, row), "overdue": bool(row.next_due_at and _aware(row.next_due_at) < now and row.active)} for row in rows]


async def report_breakdown(session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
    equipment = await repo.require(session, Equipment, data["equipment_id"], "Equipment")
    equipment.status = "down"
    order_data = {key: value for key, value in data.items() if key not in {"work_type", "status", "opened_at"}}
    work_order = EquipmentWorkOrder(**order_data, work_type="repair", status="open", opened_at=datetime.now(timezone.utc))
    await repo.add(session, work_order)
    await session.commit()
    await session.refresh(equipment)
    return await serialize(session, work_order)


async def create_work_order(session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
    await repo.require(session, Equipment, data["equipment_id"], "Equipment")
    return await serialize(session, await repo.add(session, EquipmentWorkOrder(**data)))


async def update_work_order(session: AsyncSession, work_order_id: int, data: dict[str, Any]) -> dict[str, Any]:
    work_order = await repo.require(session, EquipmentWorkOrder, work_order_id, "Work order")
    for key, value in data.items():
        if value is not None and hasattr(work_order, key):
            setattr(work_order, key, value)
    if data.get("status") == "closed":
        work_order.closed_at = work_order.closed_at or datetime.now(timezone.utc)
        equipment = await repo.require(session, Equipment, work_order.equipment_id, "Equipment")
        if not await repo.query(session, EquipmentWorkOrder, conditions=[EquipmentWorkOrder.equipment_id == equipment.id, EquipmentWorkOrder.status.in_(("open", "in_progress", "escalated"))]):
            equipment.status = "operational"
    await session.commit()
    await session.refresh(work_order)
    return await serialize(session, work_order)


async def escalate_work_order(session: AsyncSession, work_order_id: int) -> dict[str, Any]:
    work_order = await repo.require(session, EquipmentWorkOrder, work_order_id, "Work order")
    if work_order.status in {"closed", "cancelled"}:
        raise ValueError("A closed work order cannot be escalated")
    work_order.escalation_level += 1
    work_order.status = "escalated"
    due_at = _aware(work_order.due_at) if work_order.due_at else None
    if not due_at or due_at < datetime.now(timezone.utc):
        work_order.due_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(work_order)
    return await serialize(session, work_order)


async def list_work_orders(
    session: AsyncSession,
    *,
    equipment_id: int | None = None,
    status: str | None = None,
    assigned_to: str | None = None,
) -> list[dict[str, Any]]:
    conditions = []
    if equipment_id:
        conditions.append(EquipmentWorkOrder.equipment_id == equipment_id)
    if status:
        conditions.append(EquipmentWorkOrder.status == status)
    if assigned_to:
        conditions.append(EquipmentWorkOrder.assigned_to == assigned_to)
    rows = await repo.query(session, EquipmentWorkOrder, conditions=conditions, order_by=[EquipmentWorkOrder.opened_at.desc()])
    now = datetime.now(timezone.utc)
    return [{**await serialize(session, row), "overdue": bool(row.due_at and _aware(row.due_at) < now and row.status not in {"closed", "cancelled"})} for row in rows]


async def get_equipment_service_history(session: AsyncSession, equipment_id: int) -> list[dict[str, Any]]:
    return await list_work_orders(session, equipment_id=equipment_id)


async def get_repeat_fault_analysis(session: AsyncSession, equipment_id: int) -> dict[str, Any]:
    equipment = await repo.require(session, Equipment, equipment_id, "Equipment")
    work_orders = await list_work_orders(session, equipment_id=equipment_id)
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for order in work_orders:
        grouped[order["fault_code"] or order["issue"]].append(order)
    repeated = [{"fault": fault, "occurrences": len(rows), "total_cost": sum(row["repair_cost"] for row in rows), "total_downtime_hours": sum(row["downtime_hours"] for row in rows)} for fault, rows in grouped.items()]
    total_cost = sum(order["repair_cost"] for order in work_orders)
    repair_count = len(work_orders)
    age_years = max(0, (datetime.now(timezone.utc).year - equipment.installed_at.year)) if equipment.installed_at else None
    recommendation = "monitor"
    if repair_count >= 4 or total_cost >= max(float(equipment.purchase_cost) * 0.5, 1):
        recommendation = "replace"
    elif repair_count >= 2:
        recommendation = "inspect"
    return {
        "equipment": await serialize(session, equipment),
        "repair_count": repair_count,
        "total_repair_cost": total_cost,
        "age_years": age_years,
        "repeated_faults": sorted(repeated, key=lambda row: row["occurrences"], reverse=True),
        "repair_or_replace_recommendation": recommendation,
    }


async def equipment_overview(session: AsyncSession, equipment_id: int) -> dict[str, Any]:
    equipment = await repo.require(session, Equipment, equipment_id, "Equipment")
    contracts = await list_equipment_contracts(session, equipment_id)
    logs = await list_temperature_logs(session, equipment_id)
    schedules = [row for row in await list_maintenance_schedules(session, equipment_id)]
    work_orders = await list_work_orders(session, equipment_id=equipment_id)
    return {
        **await serialize(session, equipment),
        "contracts": contracts,
        "latest_temperature": logs[0] if logs else None,
        "temperature_logs": logs,
        "maintenance_schedules": schedules,
        "work_orders": work_orders,
        "open_work_orders": [row for row in work_orders if row["status"] not in {"closed", "cancelled"}],
    }


async def seed_if_empty(session: AsyncSession, restaurant_id: int | None = None) -> int:
    """Seed demo inventory only when a trusted restaurant scope is supplied."""

    if restaurant_id is None:
        return 0
    items = await list_items(session, restaurant_id)
    if items:
        return 0
    try:
        for row in SEED:
            await create_stock_item(session, row, restaurant_id)
    except Exception as exc:
        if isinstance(exc, RuntimeError):
            return 0
        await session.rollback()
        return 0
    return len(SEED)
