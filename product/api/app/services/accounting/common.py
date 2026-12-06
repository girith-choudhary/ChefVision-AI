from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.accounting.models import AccountingCategory, Item, ItemVendorMapping, Supplier


def row_dict(row):
    return dict(row._mapping)


def scalar_dict(obj, exclude=("restaurant_id",)):
    return {key: value for key, value in obj.__dict__.items() if key not in exclude and not key.startswith("_")}


async def get_supplier(session: AsyncSession, supplier_id: int) -> Supplier:
    supplier = await session.get(Supplier, supplier_id)
    if supplier is None:
        raise HTTPException(404, "Supplier not found")
    return supplier


async def list_suppliers(session: AsyncSession, active_only: bool = True) -> list[Supplier]:
    query = select(Supplier).order_by(Supplier.name)
    if active_only:
        query = query.where(Supplier.active)
    return list((await session.scalars(query)).all())


async def create_supplier(session: AsyncSession, payload) -> Supplier:
    supplier = Supplier(**payload.model_dump())
    session.add(supplier)
    await session.commit()
    await session.refresh(supplier)
    return supplier


async def update_supplier(session: AsyncSession, supplier_id: int, payload) -> Supplier:
    supplier = await get_supplier(session, supplier_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(supplier, key, value)
    await session.commit()
    await session.refresh(supplier)
    return supplier


async def create_vendor_mapping(session: AsyncSession, payload) -> ItemVendorMapping:
    query = select(Item).where(Item.id == payload.item_id)
    if await session.scalar(query) is None:
        raise HTTPException(404, "Item not found")
    await get_supplier(session, payload.supplier_id)
    mapping = ItemVendorMapping(**payload.model_dump())
    session.add(mapping)
    await session.commit()
    await session.refresh(mapping)
    return mapping


async def list_vendor_mappings(
    session: AsyncSession,
    restaurant_id: int,
    supplier_id: int | None = None,
    item_id: int | None = None,
) -> list[ItemVendorMapping]:
    query = select(ItemVendorMapping).where(ItemVendorMapping.restaurant_id == restaurant_id)
    if supplier_id:
        query = query.where(ItemVendorMapping.supplier_id == supplier_id)
    if item_id:
        query = query.where(ItemVendorMapping.item_id == item_id)
    return list((await session.scalars(query.order_by(ItemVendorMapping.id))).all())


async def create_accounting_category(session: AsyncSession, payload) -> AccountingCategory:
    category = AccountingCategory(**payload.model_dump())
    session.add(category)
    await session.commit()
    await session.refresh(category)
    return category


async def list_accounting_categories(session: AsyncSession, restaurant_id: int) -> list[AccountingCategory]:
    query = select(AccountingCategory).where(AccountingCategory.restaurant_id == restaurant_id)
    return list((await session.scalars(query.order_by(AccountingCategory.name))).all())
