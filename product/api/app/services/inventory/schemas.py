from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class InventoryItemOut(BaseModel):
    id: int
    name: str
    category: str
    location: str
    quantity: float
    unit: str
    conversion: str
    unit_cost: float
    cost_source: str
    par_level: float
    par_unit: str

    model_config = {"from_attributes": True}


class InventoryItemCreate(BaseModel):
    name: str
    category: str = "Uncategorized"
    location: str = "Main kitchen"
    quantity: float = 0
    unit: str = "ea"
    conversion: str = ""
    unit_cost: float = 0
    cost_source: str = ""
    par_level: float = 0
    par_unit: str = ""
    desired_level: float = 0
    opening_quantity: float = 0
    yield_factor: float = 1
    restaurant_id: int = 1


class StockCountLineInput(BaseModel):
    inventory_item_id: int
    counted_quantity: float | None = None


class StockCountCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sheet_name: str
    restaurant_id: int = 1
    created_by: str = ""
    notes: str = ""
    lines: list[StockCountLineInput] = []


class StockCountSubmit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    counted_by: str
    counted_at: datetime | None = None
    lines: list[StockCountLineInput] = []
    notes: str = ""


class StockMovementCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inventory_item_id: int
    transaction_type: str
    quantity_delta: float
    unit_cost: float | None = None
    reason: str = ""
    reference: str = ""
    occurred_at: datetime | None = None
    restaurant_id: int = 1


class TheoreticalUsageLine(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inventory_item_id: int
    theoretical_quantity: float
    source: str = "POS"
    period_start: datetime | None = None
    period_end: datetime | None = None


class ChecklistTemplateItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    description: str = ""
    item_type: str = "pass_fail"
    minimum_temperature: float | None = None
    maximum_temperature: float | None = None
    temperature_unit: str = "C"
    requires_photo: bool = False
    standard_photo_url: str = ""
    position: int = 0


class ChecklistTemplateCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    template_type: str = "operational"
    recurrence: str = "daily"
    outlet: str = "Main"
    department: str = "Kitchen"
    shift: str = ""
    assigned_role: str = ""
    assigned_employee: str = ""
    reminder_minutes: int = 0
    escalation_minutes: int = 0
    sop_url: str = ""
    restaurant_id: int = 1
    items: list[ChecklistTemplateItemInput] = []


class ChecklistRunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_id: int
    scheduled_for: datetime | None = None
    due_at: datetime | None = None
    assigned_role: str = ""
    assigned_employee: str = ""
    outlet: str | None = None
    department: str | None = None
    shift: str | None = None
    restaurant_id: int = 1


class ChecklistResultCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    checklist_run_id: int
    template_item_id: int
    passed: bool | None = None
    value: str = ""
    photo_evidence_url: str = ""
    ai_verification: bool | None = None
    notes: str = ""
    completed_by: str
    completed_at: datetime | None = None


class CorrectiveActionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    checklist_run_id: int
    checklist_result_id: int | None = None
    title: str
    description: str = ""
    owner_employee: str = ""
    owner_role: str = ""
    due_at: datetime | None = None


class CorrectiveActionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str | None = None
    owner_employee: str | None = None
    owner_role: str | None = None
    due_at: datetime | None = None
    escalation_level: int | None = None
    closed_by: str | None = None


class EquipmentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    asset_tag: str = ""
    category: str = ""
    outlet: str = "Main"
    location: str = ""
    serial_number: str = ""
    status: str = "operational"
    sensor_id: str = ""
    minimum_temperature: float | None = None
    maximum_temperature: float | None = None
    temperature_unit: str = "C"
    purchase_cost: float = 0
    installed_at: date | None = None
    restaurant_id: int = 1


class EquipmentContractCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equipment_id: int
    contract_type: str = "maintenance"
    provider: str = ""
    start_date: date | None = None
    end_date: date | None = None
    terms: str = ""
    status: str = "active"


class EquipmentTemperatureInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equipment_id: int
    temperature: float
    temperature_unit: str | None = None
    source: str = "sensor"
    recorded_at: datetime | None = None
    acknowledged_by: str = ""


class MaintenanceScheduleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equipment_id: int
    title: str
    frequency: str = "monthly"
    interval_days: int = 30
    next_due_at: datetime | None = None
    assigned_to: str = ""
    checklist_template_id: int | None = None


class WorkOrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equipment_id: int
    issue: str
    work_type: str = "repair"
    fault_code: str = ""
    priority: str = "normal"
    reported_by: str = ""
    assigned_to: str = ""
    due_at: datetime | None = None


class WorkOrderUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str | None = None
    assigned_to: str | None = None
    due_at: datetime | None = None
    priority: str | None = None
    escalation_level: int | None = None
    repair_cost: float | None = None
    downtime_hours: float | None = None
    resolution_notes: str | None = None
