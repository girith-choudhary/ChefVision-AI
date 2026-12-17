import asyncio
from datetime import date
from decimal import Decimal

import pytest

from app.core.context import RequestContext, reset_current_request_context, set_current_request_context
from app.services.forecasting.service import (
    PosReceiptImport,
    PosReceiptItemImport,
    _rows,
    import_pos_receipts,
)


class _EmptyResult:
    def __iter__(self):
        return iter(())


class _CapturingSession:
    def __init__(self):
        self.values = None

    async def execute(self, statement, values):
        self.values = values
        return _EmptyResult()


def _context(restaurant_id: int = 3) -> RequestContext:
    return RequestContext(
        user_id=1,
        external_user_id="test-user",
        tenant_id=restaurant_id,
        restaurant_id=restaurant_id,
        restaurant_ids=frozenset({restaurant_id}),
        roles=frozenset({"manager"}),
        request_id="test-request",
    )


def test_rows_overrides_untrusted_restaurant_id():
    session = _CapturingSession()
    token = set_current_request_context(_context(3))
    try:
        asyncio.run(
            _rows(
                session,
                "SELECT 1 WHERE restaurant_id = :restaurant_id",
                {"restaurant_id": 999},
            )
        )
    finally:
        reset_current_request_context(token)

    assert session.values == {"restaurant_id": 3}


def test_pos_import_schema_has_no_restaurant_id():
    receipt = PosReceiptImport(
        receipt_number="R-1",
        business_date=date.today(),
        items=[
            PosReceiptItemImport(
                recipe_id=1,
                quantity=Decimal("1"),
                gross_price=Decimal("10"),
                net_price=Decimal("10"),
            )
        ],
    )

    assert not hasattr(receipt, "restaurant_id")


class _ScalarResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value

    def scalar_one(self):
        return self.value


class _ImportSession:
    def __init__(self):
        self.results = [_ScalarResult(None), _ScalarResult(55), _ScalarResult(None)]
        self.parameters = []
        self.rolled_back = False

    async def execute(self, statement, values):
        self.parameters.append(values)
        return self.results.pop(0)

    async def commit(self):
        return None

    async def rollback(self):
        self.rolled_back = True


def test_pos_import_rejects_recipe_from_another_restaurant():
    session = _ImportSession()
    receipt = PosReceiptImport(
        receipt_number="R-2",
        business_date=date.today(),
        items=[
            PosReceiptItemImport(
                recipe_id=77,
                quantity=Decimal("1"),
                gross_price=Decimal("10"),
                net_price=Decimal("10"),
            )
        ],
    )

    with pytest.raises(ValueError, match="does not belong to restaurant 3"):
        asyncio.run(import_pos_receipts(session, [receipt], 3))

    assert session.parameters[0]["r"] == 3
    assert session.parameters[-1] == {"recipe": 77, "restaurant": 3}
    assert session.rolled_back is True
