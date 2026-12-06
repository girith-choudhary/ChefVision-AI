"""Database introspection helpers for the read-only DB explorer."""

import re

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

_IDENTIFIER = re.compile(r"[a-z_][a-z0-9_]*")


def _validate_identifier(value: str) -> str:
    if not _IDENTIFIER.fullmatch(value):
        raise HTTPException(400, "Invalid identifier")
    return value


async def _table_names(session: AsyncSession) -> list[str]:
    result = await session.execute(
        text(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
            "ORDER BY table_name"
        )
    )
    return [row[0] for row in result]


async def _columns(session: AsyncSession, table: str) -> list[dict]:
    _validate_identifier(table)
    result = await session.execute(
        text(
            "SELECT column_name, data_type, is_nullable FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = :table_name "
            "ORDER BY ordinal_position"
        ),
        {"table_name": table},
    )
    return [
        {"name": row[0], "type": row[1], "nullable": row[2] == "YES"}
        for row in result
    ]


async def list_tables(session: AsyncSession, search: str | None = None) -> list[dict]:
    """List public tables, columns, and exact row counts."""
    names = await _table_names(session)
    if search:
        normalized = search.lower().strip()
        names = [name for name in names if normalized in name.lower()]

    tables = []
    for name in names:
        columns = await _columns(session, name)
        count = await session.execute(text(f'SELECT COUNT(*) FROM "{name}"'))
        tables.append(
            {"name": name, "columns": columns, "rows_count": count.scalar_one()}
        )
    return tables


async def table_columns(session: AsyncSession, table: str) -> dict:
    """Return one table's column metadata."""
    if table not in await _table_names(session):
        raise HTTPException(404, "Table not found")
    return {"table": table, "columns": await _columns(session, table)}


async def list_rows(
    session: AsyncSession,
    table: str,
    *,
    limit: int,
    offset: int,
    order_by: str | None,
) -> dict:
    """Read a bounded page from a public base table."""
    _validate_identifier(table)
    if table not in await _table_names(session):
        raise HTTPException(404, "Table not found")

    total_result = await session.execute(text(f'SELECT COUNT(*) FROM "{table}"'))
    query = f'SELECT * FROM "{table}"'
    parameters: dict = {"limit": limit, "offset": offset}
    if order_by:
        _validate_identifier(order_by)
        column_names = {column["name"] for column in await _columns(session, table)}
        if order_by not in column_names:
            raise HTTPException(400, "Invalid order column")
        query += f' ORDER BY "{order_by}"'
    query += " LIMIT :limit OFFSET :offset"
    result = await session.execute(text(query), parameters)
    return {
        "table": table,
        "limit": limit,
        "offset": offset,
        "total": total_result.scalar_one(),
        "rows": [dict(row._mapping) for row in result],
    }
