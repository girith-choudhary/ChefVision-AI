from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class SupplierCreate(BaseModel):
    restaurant_id: int
    name: str = Field(min_length=1, max_length=180)
    email: str | None = None
    phone: str | None = None
    active: bool = True


class SupplierUpdate(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    active: bool | None = None


class InvoiceLineCreate(BaseModel):
    item_id: int
    quantity: Decimal = Field(gt=0)
    unit_cost: Decimal = Field(ge=0)
    purchase_order_item_id: int | None = None


class InvoiceCreate(BaseModel):
    restaurant_id: int
    supplier_id: int
    invoice_number: str = Field(min_length=1, max_length=80)
    invoice_date: date
    due_date: date | None = None
    purchase_order_id: int | None = None
    tax: Decimal = Field(default=Decimal("0"), ge=0)
    currency: str = "USD"
    notes: str | None = None
    lines: list[InvoiceLineCreate] = Field(min_length=1)


class VendorMappingCreate(BaseModel):
    restaurant_id: int
    item_id: int
    supplier_id: int
    vendor_sku: str | None = None
    vendor_name: str | None = None
    active: bool = True


class AccountingCategoryCreate(BaseModel):
    restaurant_id: int
    name: str = Field(min_length=1, max_length=80)
    item_category: str | None = Field(default=None, max_length=80)
    notes: str | None = None


class IntegrationCreate(BaseModel):
    target: str = Field(min_length=1, max_length=80)
    external_id: str | None = None
    request_data: dict = Field(default_factory=dict)


class PurchaseOrderLineCreate(BaseModel):
    item_id: int
    quantity_ordered: Decimal = Field(gt=0)
    ordered_unit_cost: Decimal = Field(ge=0)


class PurchaseOrderCreate(BaseModel):
    restaurant_id: int
    supplier_id: int
    order_number: str = Field(min_length=1, max_length=60)
    supplier_contract_id: int | None = None
    expected_date: date | None = None
    notes: str | None = None
    integration_source: str | None = None
    lines: list[PurchaseOrderLineCreate] = Field(min_length=1)


class BillPaymentCreate(BaseModel):
    restaurant_id: int
    invoice_id: int
    amount: Decimal = Field(gt=0)
    currency: str = "USD"
    payment_method: str = "ach"
    reference: str | None = None
    scheduled_for: datetime | None = None
    mark_paid: bool = False


class LaborEmployeeCreate(BaseModel):
    employee_number: str
    name: str
    role: str
    pay_rate: Decimal = Field(default=Decimal("0"), ge=0)


class LaborTimesheetEvent(BaseModel):
    employee_number: str
    employee_name: str = ""
    role: str = "Team Member"
    pay_rate: Decimal = Field(default=Decimal("0"), ge=0)
    event_type: str = Field(pattern="^(clock_in|clock_out)$")
    event_at: datetime


class LaborImportCreate(BaseModel):
    restaurant_id: int
    source: str = Field(min_length=1, max_length=80)
    external_id: str | None = None
    period_start: date
    period_end: date
    employees: list[LaborEmployeeCreate] = Field(default_factory=list)
    events: list[LaborTimesheetEvent] = Field(default_factory=list)


class ExportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    invoice_id: int | None
    purchase_order_id: int | None
    target: str
    external_id: str | None
    status: str
