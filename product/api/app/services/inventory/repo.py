from collections.abc import Sequence
from typing import Any

from sqlalchemy import ColumnExpressionArgument, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.inventory.models import InventoryItem


async def list_items(session: AsyncSession) -> list[InventoryItem]:
    result = await session.execute(select(InventoryItem).order_by(InventoryItem.name))
    return list(result.scalars())


async def add_item(session: AsyncSession, item: InventoryItem) -> InventoryItem:
    session.add(item)
    await session.commit()
    await session.refresh(item)
    return item


async def query(
    session: AsyncSession,
    model: type[Any],
    *,
    conditions: Sequence[ColumnExpressionArgument[bool]] = (),
    order_by: Sequence[ColumnExpressionArgument[Any]] = (),
) -> list[Any]:
    statement = select(model)
    for condition in conditions:
        statement = statement.where(condition)
    for order_column in order_by:
        statement = statement.order_by(order_column)
    result = await session.execute(statement)
    return list(result.scalars())


async def first(
    session: AsyncSession,
    model: type[Any],
    condition: ColumnExpressionArgument[bool],
) -> Any | None:
    result = await session.execute(select(model).where(condition).limit(1))
    return result.scalar_one_or_none()


async def get(session: AsyncSession, model: type[Any], row_id: int) -> Any | None:
    return await first(session, model, model.id == row_id)


async def require(session: AsyncSession, model: type[Any], row_id: int, label: str) -> Any:
    row = await get(session, model, row_id)
    if row is None:
        raise KeyError(f"{label} {row_id} not found")
    return row


async def add(session: AsyncSession, row: Any) -> Any:
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row
