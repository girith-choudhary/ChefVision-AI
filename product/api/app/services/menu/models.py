from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint, BigInteger, Identity, LargeBinary, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.services.accounting.models import (
    Invoice,
    InvoiceItem,
    Item,
    ItemCost,
    ItemStock,
    ItemTransaction,
    Restaurant,
    Supplier,
)


__all__ = [
    "Invoice",
    "InvoiceItem",
    "Item",
    "ItemCost",
    "ItemStock",
    "ItemTransaction",
    "Restaurant",
    "Supplier",
]


class Recipe(Base):
    __tablename__ = "recipes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"))
    menu_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("menus.id"))
    name: Mapped[str] = mapped_column(String(180))
    category: Mapped[str | None] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class RecipeItem(Base):
    __tablename__ = "recipe_items"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recipe_id: Mapped[int] = mapped_column(ForeignKey("recipes.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("recipe_id", "item_id"),)


class CustomerReceipt(Base):
    __tablename__ = "customer_receipts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"))
    receipt_number: Mapped[str] = mapped_column(String(80))
    business_date: Mapped[date] = mapped_column(Date)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CustomerReceiptItem(Base):
    __tablename__ = "customer_receipt_items"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_receipt_id: Mapped[int] = mapped_column(ForeignKey("customer_receipts.id"))
    recipe_id: Mapped[int] = mapped_column(ForeignKey("recipes.id"))
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    gross_price: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    discount: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=0)
    net_price: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (CheckConstraint("quantity > 0"),)


class MenuUpload(Base):
    """SQLAlchemy mirror of public.menu_uploads."""

    __tablename__ = "menu_uploads"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("restaurants.id"))
    menu_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("menus.id"))
    filename: Mapped[str] = mapped_column(Text)
    content_type: Mapped[str] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    storage_key: Mapped[str | None] = mapped_column(Text)
    file: Mapped[bytes | None] = mapped_column(LargeBinary)
    extraction: Mapped[dict] = mapped_column(JSONB, default=dict)
    uploaded_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Menu(Base):
    """SQLAlchemy mirror of public.menus."""

    __tablename__ = "menus"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("restaurants.id"))
    status: Mapped[str] = mapped_column(String(24), default="processing")
    document_urls: Mapped[list] = mapped_column(JSONB, default=list)
    parsed_data: Mapped[dict] = mapped_column(JSONB, default=dict)
    structured_data: Mapped[dict] = mapped_column(JSONB, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text)
    uploaded_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
