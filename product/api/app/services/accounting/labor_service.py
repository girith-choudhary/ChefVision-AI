from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.accounting.common import row_dict
from app.services.accounting.models import (
    Employee,
    Invoice,
    LaborImportBatch,
    Restaurant,
    Timesheet,
)


def _pairs(events: list[Timesheet]) -> list[tuple[Timesheet, Timesheet]]:
    by_employee = defaultdict(list)
    for event in sorted(events, key=lambda row: (row.employee_id, row.event_at)):
        by_employee[event.employee_id].append(event)
    pairs = []
    for employee_events in by_employee.values():
        clock_in = None
        for event in employee_events:
            if event.event_type == "clock_in":
                clock_in = event
            elif clock_in is not None:
                pairs.append((clock_in, event))
                clock_in = None
    return pairs


async def labor_cost_summary(
    session: AsyncSession,
    restaurant_id: int,
    start_date: date,
    end_date: date,
) -> dict:
    if start_date > end_date:
        raise HTTPException(422, "start_date must be on or before end_date")
    employees = (await session.scalars(select(Employee).where(Employee.restaurant_id == restaurant_id))).all()
    employee_map = {employee.id: employee for employee in employees}
    events = (await session.scalars(
        select(Timesheet)
        .where(Timesheet.employee_id.in_(employee_map), Timesheet.event_at >= start_date, Timesheet.event_at < end_date)
    )).all()
    by_role = defaultdict(lambda: {"hours": Decimal("0"), "cost": Decimal("0")})
    by_day = defaultdict(lambda: {"hours": Decimal("0"), "cost": Decimal("0")})
    by_employee = defaultdict(lambda: {"hours": Decimal("0"), "cost": Decimal("0")})
    for clock_in, clock_out in _pairs(events):
        employee = employee_map[clock_in.employee_id]
        hours = Decimal(str((clock_out.event_at - clock_in.event_at).total_seconds() / 3600))
        if hours <= 0:
            continue
        cost = hours * employee.pay_rate
        day = clock_in.event_at.date()
        if day < start_date or day >= end_date:
            continue
        by_role[employee.role]["hours"] += hours
        by_role[employee.role]["cost"] += cost
        by_day[str(day)]["hours"] += hours
        by_day[str(day)]["cost"] += cost
        by_employee[employee.id]["name"] = employee.name
        by_employee[employee.id]["hours"] += hours
        by_employee[employee.id]["cost"] += cost
    total_cost = sum(value["cost"] for value in by_role.values())
    return {
        "period": {"start": start_date, "end": end_date, "end_inclusive": False},
        "total_labor_cost": total_cost,
        "total_hours": sum(value["hours"] for value in by_role.values()),
        "by_role": dict(by_role),
        "by_day": dict(by_day),
        "by_employee": [{"employee_id": employee_id, **value} for employee_id, value in by_employee.items()],
    }


async def prime_cost_summary(
    session: AsyncSession,
    restaurant_id: int,
    start_date: date,
    end_date: date,
) -> dict:
    labor = await labor_cost_summary(session, restaurant_id, start_date, end_date)
    invoices = (await session.scalars(
        select(Invoice).where(
            Invoice.restaurant_id == restaurant_id,
            Invoice.invoice_date >= start_date,
            Invoice.invoice_date < end_date,
        )
    )).all()
    food_cost = sum(invoice.subtotal for invoice in invoices)
    labor_cost = labor["total_labor_cost"]
    return {
        "period": labor["period"],
        "food_cost": food_cost,
        "labor_cost": labor_cost,
        "prime_cost": food_cost + labor_cost,
        "labor_summary": labor,
    }


async def _ensure_employee(session: AsyncSession, restaurant_id: int, employee_number: str, name: str, role: str, pay_rate: Decimal) -> Employee:
    employee = await session.scalar(select(Employee).where(
        Employee.restaurant_id == restaurant_id,
        Employee.employee_number == employee_number,
    ))
    if employee:
        return employee
    employee = Employee(
        restaurant_id=restaurant_id,
        employee_number=employee_number,
        name=name or employee_number,
        role=role or "Team Member",
        pay_rate=pay_rate,
    )
    session.add(employee)
    await session.flush()
    return employee


async def import_labor_data(session: AsyncSession, payload) -> dict:
    if await session.get(Restaurant, payload.restaurant_id) is None:
        raise HTTPException(404, "Restaurant not found")
    if payload.period_start > payload.period_end:
        raise HTTPException(422, "period_start must be on or before period_end")
    employees = {}
    for employee_data in payload.employees:
        employee = await _ensure_employee(
            session,
            payload.restaurant_id,
            employee_data.employee_number,
            employee_data.name,
            employee_data.role,
            employee_data.pay_rate,
        )
        employees[employee.employee_number] = employee
    event_count = 0
    for event_data in payload.events:
        if event_data.employee_number in employees:
            employee = employees[event_data.employee_number]
        else:
            employee = await _ensure_employee(
                session,
                payload.restaurant_id,
                event_data.employee_number,
                event_data.employee_name,
                event_data.role,
                event_data.pay_rate,
            )
        session.add(Timesheet(
            employee_id=employee.id,
            event_type=event_data.event_type,
            event_at=event_data.event_at,
            source=payload.source,
            notes=f"Import {payload.external_id or 'manual'}",
        ))
        event_count += 1
    batch = LaborImportBatch(
        restaurant_id=payload.restaurant_id,
        source=payload.source,
        external_id=payload.external_id,
        period_start=payload.period_start,
        period_end=payload.period_end,
        status="completed",
        employee_count=len(employees),
        event_count=event_count,
        payload={"employee_numbers": list(employees)},
    )
    session.add(batch)
    await session.commit()
    await session.refresh(batch)
    return {
        "batch": {key: value for key, value in batch.__dict__.items() if not key.startswith("_")},
        "employees_created_or_updated": len(employees),
        "events_imported": event_count,
    }


async def list_labor_imports(session: AsyncSession, restaurant_id: int) -> list[dict]:
    rows = (await session.scalars(
        select(LaborImportBatch)
        .where(LaborImportBatch.restaurant_id == restaurant_id)
        .order_by(LaborImportBatch.created_at.desc())
    )).all()
    return [{key: value for key, value in row.__dict__.items() if not key.startswith("_")} for row in rows]
