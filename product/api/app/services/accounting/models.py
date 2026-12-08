from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ENUM
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


ITEM_TRANSACTION_TYPES = (
    "purchase",
    "sale_usage",
    "waste",
    "count_adjustment",
    "return",
    "correction",
)


class Restaurant(Base):
    __tablename__ = "restaurants"
    __table_args__ = {"extend_existing": True}
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    name: Mapped[str]


class Item(Base):
    __tablename__ = "items"
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    name: Mapped[str]
    category: Mapped[str]
    base_unit: Mapped[str]
    description: Mapped[str | None]
    active: Mapped[bool] = mapped_column(default=True)


class ItemStock(Base):
    __tablename__ = "item_stock"
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=0)
    par_quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=0)
    par_unit: Mapped[str] = mapped_column(String(24), default="")
    location: Mapped[str] = mapped_column(String(60), default="Main kitchen")
    conversion: Mapped[str] = mapped_column(String(60), default="")
    desired_level: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=0)
    opening_quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=0)
    yield_factor: Mapped[Decimal] = mapped_column(Numeric(8, 4), default=1)


class Supplier(Base):
    __tablename__ = "suppliers"
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"))
    name: Mapped[str]
    email: Mapped[str | None]
    phone: Mapped[str | None]
    active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SupplierContract(Base):
    __tablename__ = "supplier_contracts"
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"))
    name: Mapped[str]
    start_date: Mapped[date]
    end_date: Mapped[date | None]
    payment_terms: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="active")


class SupplierContractItem(Base):
    __tablename__ = "supplier_contract_items"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    supplier_contract_id: Mapped[int] = mapped_column(ForeignKey("supplier_contracts.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    agreed_unit_cost: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    vendor_sku: Mapped[str | None]
    vendor_name: Mapped[str | None]
    currency: Mapped[str] = mapped_column(String(3), default="USD")


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"))
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    supplier_contract_id: Mapped[int | None] = mapped_column(ForeignKey("supplier_contracts.id"))
    order_number: Mapped[str] = mapped_column(unique=True)
    status: Mapped[str] = mapped_column(default="draft")
    order_date: Mapped[date]
    expected_date: Mapped[date | None]
    notes: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    purchase_order_id: Mapped[int] = mapped_column(ForeignKey("purchase_orders.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    quantity_ordered: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    quantity_invoiced: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=0)
    ordered_unit_cost: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    currency: Mapped[str] = mapped_column(String(3), default="USD")


class Invoice(Base):
    __tablename__ = "invoices"
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"))
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    purchase_order_id: Mapped[int | None] = mapped_column(ForeignKey("purchase_orders.id"))
    invoice_number: Mapped[str]
    status: Mapped[str] = mapped_column(default="received")
    invoice_date: Mapped[date]
    due_date: Mapped[date | None]
    subtotal: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    tax: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    total: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    notes: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class InvoiceItem(Base):
    __tablename__ = "invoice_items"
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    purchase_order_item_id: Mapped[int | None] = mapped_column(ForeignKey("purchase_order_items.id"))
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    unit: Mapped[str] = mapped_column(String(24), default="ea")
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    line_total: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    currency: Mapped[str] = mapped_column(String(3), default="USD")


class ItemCost(Base):
    __tablename__ = "item_costs"
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id"))
    invoice_item_id: Mapped[int | None] = mapped_column(ForeignKey("invoice_items.id"), unique=True)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    source: Mapped[str] = mapped_column(String(80), default="")
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ItemTransaction(Base):
    __tablename__ = "item_transactions"
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    transaction_type: Mapped[str] = mapped_column(
        ENUM(*ITEM_TRANSACTION_TYPES, name="item_transaction_type", create_type=False)
    )
    quantity_delta: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    reason: Mapped[str | None]
    invoice_item_id: Mapped[int | None] = mapped_column(ForeignKey("invoice_items.id"))
    inventory_count_id: Mapped[int | None]
    customer_receipt_item_id: Mapped[int | None]
    menu_item_id: Mapped[int | None]
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=0)
    reference: Mapped[str] = mapped_column(String(120), default="")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Employee(Base):
    __tablename__ = "employees"
    __table_args__ = {"extend_existing": True}
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"))
    employee_number: Mapped[str]
    name: Mapped[str]
    email: Mapped[str | None]
    phone: Mapped[str | None]
    role: Mapped[str]
    pay_type: Mapped[str] = mapped_column(default="hourly")
    pay_rate: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    hire_date: Mapped[date | None]
    termination_date: Mapped[date | None]
    active: Mapped[bool] = mapped_column(default=True)


class Timesheet(Base):
    __tablename__ = "timesheets"
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    event_type: Mapped[str]
    event_at: Mapped[datetime]
    source: Mapped[str] = mapped_column(String(60), default="manual")
    notes: Mapped[str | None]


class UploadedDocument(Base):
    __tablename__ = "uploaded_documents"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    restaurant_id: Mapped[int | None] = mapped_column(ForeignKey("restaurants.id"))
    source: Mapped[str] = mapped_column(String(40), default="accounting")
    source_channel: Mapped[str] = mapped_column(String(40), default="upload")
    filename: Mapped[str]
    content_type: Mapped[str | None]
    size_bytes: Mapped[int] = mapped_column(default=0)
    classification: Mapped[str] = mapped_column(String(60), default="asis")
    classification_confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    classification_data: Mapped[dict] = mapped_column(JSON, default=dict)
    extraction_method: Mapped[str] = mapped_column(String(40), default="reducto")
    extraction_data: Mapped[dict] = mapped_column(JSON, default=dict)
    target_table: Mapped[str | None]
    target_id: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AccountingExport(Base):
    __tablename__ = "accounting_exports"
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    invoice_id: Mapped[int | None] = mapped_column(ForeignKey("invoices.id"))
    purchase_order_id: Mapped[int | None] = mapped_column(ForeignKey("purchase_orders.id"))
    target: Mapped[str]
    external_id: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="queued")
    request_data: Mapped[dict] = mapped_column(JSON, default=dict)
    response_data: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AccountingCategory(Base):
    __tablename__ = "accounting_categories"
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"))
    name: Mapped[str] = mapped_column(String(80))
    item_category: Mapped[str | None] = mapped_column(String(80))
    notes: Mapped[str | None] = mapped_column(Text)


class BillPayment(Base):
    __tablename__ = "bill_payments"
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"))
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    status: Mapped[str] = mapped_column(String(24), default="scheduled")
    payment_method: Mapped[str] = mapped_column(String(40), default="ach")
    reference: Mapped[str | None]
    scheduled_for: Mapped[datetime | None]
    paid_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LaborImportBatch(Base):
    __tablename__ = "labor_import_batches"
    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"))
    source: Mapped[str] = mapped_column(String(80))
    external_id: Mapped[str | None]
    period_start: Mapped[date]
    period_end: Mapped[date]
    status: Mapped[str] = mapped_column(String(24), default="completed")
    employee_count: Mapped[int] = mapped_column(default=0)
    event_count: Mapped[int] = mapped_column(default=0)
    message: Mapped[str | None] = mapped_column(Text)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
