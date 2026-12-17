from datetime import date
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.accounting.models import (
    AccountingCategory,
    Item,
    Supplier,
    SupplierContract,
    SupplierContractItem,
    Invoice,
)


def row_dict(row):
    return dict(row._mapping)


def scalar_dict(obj, exclude=("restaurant_id",)):
    return {key: value for key, value in obj.__dict__.items() if key not in exclude and not key.startswith("_")}


async def get_supplier(
    session: AsyncSession, supplier_id: int, restaurant_id: int | None = None
) -> Supplier:
    query = select(Supplier).where(Supplier.id == supplier_id)
    if restaurant_id is not None:
        query = query.where(Supplier.restaurant_id == restaurant_id)
    supplier = await session.scalar(query)
    if supplier is None:
        raise HTTPException(404, "Supplier not found")
    return supplier


async def list_suppliers(
    session: AsyncSession, active_only: bool = True, *, restaurant_id: int
) -> list[dict]:
    query = (
        select(
            Supplier,
            func.count(Invoice.id).label("invoice_count"),
            func.coalesce(func.sum(Invoice.total), Decimal("0")).label("total_spend"),
        )
        .outerjoin(
            Invoice,
            (Invoice.supplier_id == Supplier.id)
            & (Invoice.restaurant_id == Supplier.restaurant_id),
        )
        .where(Supplier.restaurant_id == restaurant_id)
        .group_by(Supplier.id)
        .order_by(Supplier.name)
    )
    if active_only:
        query = query.where(Supplier.active)
    rows = (await session.execute(query)).all()
    return [
        {
            **scalar_dict(supplier, exclude=()),
            "invoice_count": invoice_count,
            "total_spend": total_spend,
            "on_time_rate": None,
            "price_increase_count": None,
        }
        for supplier, invoice_count, total_spend in rows
    ]


async def create_supplier(
    session: AsyncSession, payload, *, restaurant_id: int
) -> Supplier:
    supplier = Supplier(restaurant_id=restaurant_id, **payload.model_dump())
    session.add(supplier)
    await session.commit()
    await session.refresh(supplier)
    return supplier


async def update_supplier(
    session: AsyncSession, supplier_id: int, payload, *, restaurant_id: int
) -> Supplier:
    supplier = await get_supplier(session, supplier_id, restaurant_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(supplier, key, value)
    await session.commit()
    await session.refresh(supplier)
    return supplier


async def create_vendor_mapping(
    session: AsyncSession, payload, *, restaurant_id: int
) -> SupplierContractItem:
    query = select(Item).where(Item.id == payload.item_id)
    if await session.scalar(query) is None:
        raise HTTPException(404, "Item not found")
    await get_supplier(session, payload.supplier_id, restaurant_id)
    contract = await session.scalar(
        select(SupplierContract).where(
            SupplierContract.supplier_id == payload.supplier_id,
            SupplierContract.restaurant_id == restaurant_id,
        )
    )
    if contract is None:
        contract = SupplierContract(
            supplier_id=payload.supplier_id,
            restaurant_id=restaurant_id,
            name="Vendor mapping terms",
            start_date=date.today(),
            status="active" if payload.active else "inactive",
        )
        session.add(contract)
        await session.flush()

    contract_item = await session.scalar(
        select(SupplierContractItem).where(
            SupplierContractItem.supplier_contract_id == contract.id,
            SupplierContractItem.item_id == payload.item_id,
        )
    )
    if contract_item is None:
        contract_item = SupplierContractItem(
            supplier_contract_id=contract.id,
            item_id=payload.item_id,
            agreed_unit_cost=Decimal("0"),
            vendor_sku=payload.vendor_sku,
            vendor_name=payload.vendor_name,
        )
        session.add(contract_item)
    else:
        contract_item.vendor_sku = payload.vendor_sku or contract_item.vendor_sku
        contract_item.vendor_name = payload.vendor_name or contract_item.vendor_name

    await session.commit()
    await session.refresh(contract_item)
    return contract_item


async def list_vendor_mappings(
    session: AsyncSession,
    restaurant_id: int,
    supplier_id: int | None = None,
    item_id: int | None = None,
) -> list[SupplierContractItem]:
    query = (
        select(SupplierContractItem)
        .join(SupplierContract, SupplierContract.id == SupplierContractItem.supplier_contract_id)
        .where(SupplierContract.restaurant_id == restaurant_id)
    )
    if supplier_id:
        query = query.where(SupplierContract.supplier_id == supplier_id)
    if item_id:
        query = query.where(SupplierContractItem.item_id == item_id)
    return list((await session.scalars(query.order_by(SupplierContractItem.id))).all())


async def create_accounting_category(
    session: AsyncSession, payload, *, restaurant_id: int
) -> AccountingCategory:
    category = AccountingCategory(
        restaurant_id=restaurant_id, **payload.model_dump()
    )
    session.add(category)
    await session.commit()
    await session.refresh(category)
    return category


async def list_accounting_categories(session: AsyncSession, restaurant_id: int) -> list[AccountingCategory]:
    query = select(AccountingCategory).where(AccountingCategory.restaurant_id == restaurant_id)
    return list((await session.scalars(query.order_by(AccountingCategory.name))).all())
