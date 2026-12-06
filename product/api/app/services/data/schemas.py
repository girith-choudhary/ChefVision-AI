"""Request schemas for normalized integration imports."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class SalesLineIn(BaseModel):
    recipe_id: int
    quantity: Decimal = Field(gt=0)
    gross_price: Decimal = Field(ge=0)
    discount: Decimal = Field(ge=0, default=Decimal("0"))
    net_price: Decimal = Field(ge=0)


class SalesIn(BaseModel):
    restaurant_id: int
    receipt_number: str = Field(min_length=1, max_length=80)
    business_date: date
    channel: str = Field(min_length=1, max_length=40)
    closed_at: datetime | None = None
    lines: list[SalesLineIn]


class LaborEventIn(BaseModel):
    employee_id: int
    event_type: str = Field(pattern="^(clock_in|clock_out)$")
    event_at: datetime
    source: str = Field(min_length=1, max_length=60)
    notes: str | None = None


class OrderLineIn(BaseModel):
    item_id: int
    quantity_ordered: Decimal = Field(gt=0)
    ordered_unit_cost: Decimal = Field(ge=0)
    currency: str = Field(min_length=3, max_length=3)


class OrderIn(BaseModel):
    restaurant_id: int
    supplier_id: int
    supplier_contract_id: int | None = None
    order_number: str = Field(min_length=1, max_length=60)
    status: str = Field(min_length=1, max_length=24)
    order_date: date
    expected_date: date | None = None
    notes: str | None = None
    lines: list[OrderLineIn]
