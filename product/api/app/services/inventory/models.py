from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy import text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class InventoryItem(Base):
    __tablename__ = "inventory_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(
        ForeignKey("restaurants.id"), default=1, server_default=text("1")
    )
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(60), default="Uncategorized")
    location: Mapped[str] = mapped_column(String(60), default="Main kitchen")
    quantity: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    unit: Mapped[str] = mapped_column(String(16), default="ea")
    conversion: Mapped[str] = mapped_column(String(60), default="")
    unit_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    cost_source: Mapped[str] = mapped_column(String(80), default="")
    par_level: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    par_unit: Mapped[str] = mapped_column(String(16), default="")
    desired_level: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    opening_quantity: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    yield_factor: Mapped[float] = mapped_column(Numeric(6, 3), default=1)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class StockCount(Base):
    __tablename__ = "inventory_stock_counts"

    id: Mapped[int] = mapped_column(primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(default=1)
    sheet_name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(24), default="draft")
    counted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[str] = mapped_column(String(120), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class StockCountLine(Base):
    __tablename__ = "inventory_stock_count_lines"

    id: Mapped[int] = mapped_column(primary_key=True)
    stock_count_id: Mapped[int] = mapped_column(ForeignKey("inventory_stock_counts.id"))
    inventory_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"))
    expected_quantity: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    counted_quantity: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)


class StockTransaction(Base):
    __tablename__ = "inventory_stock_transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    inventory_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"))
    transaction_type: Mapped[str] = mapped_column(String(24))
    quantity_delta: Mapped[float] = mapped_column(Numeric(12, 2))
    unit_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    reason: Mapped[str] = mapped_column(String(180), default="")
    reference: Mapped[str] = mapped_column(String(120), default="")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ChecklistTemplate(Base):
    __tablename__ = "inventory_checklist_templates"

    id: Mapped[int] = mapped_column(primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(default=1)
    name: Mapped[str] = mapped_column(String(160))
    template_type: Mapped[str] = mapped_column(String(32), default="operational")
    recurrence: Mapped[str] = mapped_column(String(32), default="daily")
    outlet: Mapped[str] = mapped_column(String(120), default="Main")
    department: Mapped[str] = mapped_column(String(120), default="Kitchen")
    shift: Mapped[str] = mapped_column(String(60), default="")
    assigned_role: Mapped[str] = mapped_column(String(120), default="")
    assigned_employee: Mapped[str] = mapped_column(String(120), default="")
    reminder_minutes: Mapped[int] = mapped_column(Integer, default=0)
    escalation_minutes: Mapped[int] = mapped_column(Integer, default=0)
    sop_url: Mapped[str] = mapped_column(String(500), default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ChecklistTemplateItem(Base):
    __tablename__ = "inventory_checklist_template_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    template_id: Mapped[int] = mapped_column(ForeignKey("inventory_checklist_templates.id"))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    item_type: Mapped[str] = mapped_column(String(24), default="pass_fail")
    minimum_temperature: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    maximum_temperature: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    temperature_unit: Mapped[str] = mapped_column(String(8), default="C")
    requires_photo: Mapped[bool] = mapped_column(Boolean, default=False)
    standard_photo_url: Mapped[str] = mapped_column(String(500), default="")
    position: Mapped[int] = mapped_column(Integer, default=0)


class ChecklistRun(Base):
    __tablename__ = "inventory_checklist_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    template_id: Mapped[int] = mapped_column(ForeignKey("inventory_checklist_templates.id"))
    restaurant_id: Mapped[int] = mapped_column(default=1)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="scheduled")
    assigned_role: Mapped[str] = mapped_column(String(120), default="")
    assigned_employee: Mapped[str] = mapped_column(String(120), default="")
    outlet: Mapped[str] = mapped_column(String(120), default="Main")
    department: Mapped[str] = mapped_column(String(120), default="Kitchen")
    shift: Mapped[str] = mapped_column(String(60), default="")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_by: Mapped[str] = mapped_column(String(120), default="")
    audit_score: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ChecklistResult(Base):
    __tablename__ = "inventory_checklist_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    checklist_run_id: Mapped[int] = mapped_column(ForeignKey("inventory_checklist_runs.id"))
    template_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_checklist_template_items.id"))
    passed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    value: Mapped[str] = mapped_column(String(120), default="")
    photo_evidence_url: Mapped[str] = mapped_column(String(500), default="")
    verification_status: Mapped[str] = mapped_column(String(24), default="pending")
    verification_notes: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_by: Mapped[str] = mapped_column(String(120), default="")


class CorrectiveAction(Base):
    __tablename__ = "inventory_corrective_actions"

    id: Mapped[int] = mapped_column(primary_key=True)
    checklist_run_id: Mapped[int] = mapped_column(ForeignKey("inventory_checklist_runs.id"))
    checklist_result_id: Mapped[int | None] = mapped_column(ForeignKey("inventory_checklist_results.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    owner_employee: Mapped[str] = mapped_column(String(120), default="")
    owner_role: Mapped[str] = mapped_column(String(120), default="")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="open")
    escalation_level: Mapped[int] = mapped_column(Integer, default=0)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_by: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Equipment(Base):
    __tablename__ = "inventory_equipment"

    id: Mapped[int] = mapped_column(primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(default=1)
    name: Mapped[str] = mapped_column(String(160))
    asset_tag: Mapped[str] = mapped_column(String(80), default="")
    category: Mapped[str] = mapped_column(String(80), default="")
    outlet: Mapped[str] = mapped_column(String(120), default="Main")
    location: Mapped[str] = mapped_column(String(160), default="")
    serial_number: Mapped[str] = mapped_column(String(120), default="")
    status: Mapped[str] = mapped_column(String(24), default="operational")
    sensor_id: Mapped[str] = mapped_column(String(120), default="")
    minimum_temperature: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    maximum_temperature: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)
    temperature_unit: Mapped[str] = mapped_column(String(8), default="C")
    purchase_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    installed_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class EquipmentContract(Base):
    __tablename__ = "inventory_equipment_contracts"

    id: Mapped[int] = mapped_column(primary_key=True)
    equipment_id: Mapped[int] = mapped_column(ForeignKey("inventory_equipment.id"))
    contract_type: Mapped[str] = mapped_column(String(24), default="maintenance")
    provider: Mapped[str] = mapped_column(String(160), default="")
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    terms: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(24), default="active")


class EquipmentTemperatureLog(Base):
    __tablename__ = "inventory_equipment_temperature_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    equipment_id: Mapped[int] = mapped_column(ForeignKey("inventory_equipment.id"))
    temperature: Mapped[float] = mapped_column(Numeric(6, 2))
    temperature_unit: Mapped[str] = mapped_column(String(8), default="C")
    status: Mapped[str] = mapped_column(String(24), default="normal")
    source: Mapped[str] = mapped_column(String(24), default="sensor")
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    acknowledged_by: Mapped[str] = mapped_column(String(120), default="")


class EquipmentMaintenanceSchedule(Base):
    __tablename__ = "inventory_equipment_maintenance_schedules"

    id: Mapped[int] = mapped_column(primary_key=True)
    equipment_id: Mapped[int] = mapped_column(ForeignKey("inventory_equipment.id"))
    title: Mapped[str] = mapped_column(String(200))
    frequency: Mapped[str] = mapped_column(String(24), default="monthly")
    interval_days: Mapped[int] = mapped_column(Integer, default=30)
    next_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    assigned_to: Mapped[str] = mapped_column(String(120), default="")
    checklist_template_id: Mapped[int | None] = mapped_column(ForeignKey("inventory_checklist_templates.id"), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class EquipmentWorkOrder(Base):
    __tablename__ = "inventory_equipment_work_orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    equipment_id: Mapped[int] = mapped_column(ForeignKey("inventory_equipment.id"))
    work_type: Mapped[str] = mapped_column(String(24), default="repair")
    issue: Mapped[str] = mapped_column(String(300))
    fault_code: Mapped[str] = mapped_column(String(80), default="")
    priority: Mapped[str] = mapped_column(String(24), default="normal")
    status: Mapped[str] = mapped_column(String(24), default="open")
    reported_by: Mapped[str] = mapped_column(String(120), default="")
    assigned_to: Mapped[str] = mapped_column(String(120), default="")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    escalation_level: Mapped[int] = mapped_column(Integer, default=0)
    repair_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    downtime_hours: Mapped[float] = mapped_column(Numeric(8, 2), default=0)
    resolution_notes: Mapped[str] = mapped_column(Text, default="")
