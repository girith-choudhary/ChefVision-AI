"""Forecasting report queries.

The reporting views in this module are intentionally explicit SQL.  They are
read-only unless an endpoint is documented as a data-import operation, and they
never mutate restaurant data.
"""
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.context import require_current_request_context


async def _rows(session: AsyncSession, statement: str, values: dict | None = None) -> list[dict]:
    context = require_current_request_context()
    scoped_values = dict(values or {})
    if "restaurant_id" in scoped_values or ":restaurant_id" in statement:
        scoped_values["restaurant_id"] = context.restaurant_id
    result = await session.execute(text(statement), scoped_values)
    return [dict(row._mapping) for row in result]


async def _one(session: AsyncSession, statement: str, values: dict | None = None) -> dict:
    rows = await _rows(session, statement, values)
    return rows[0] if rows else {}


def _date_range(start: date | None, end: date | None, *, days: int = 30) -> tuple[date, date]:
    end_value = end or date.today()
    start_value = start or end_value.fromordinal(end_value.toordinal() - days + 1)
    if start_value > end_value:
        raise ValueError("start_date must be on or before end_date")
    return start_value, end_value


def unsupported_report(capability: str) -> dict:
    return {
        "capability": capability,
        "supported": False,
        "unsupported": True,
        "reason": "No budget source tables exist in the product schema.",
    }


# Core report fragments are always constrained to the active restaurant. A
# company-wide report requires a separate, explicitly authorized scope.
_ITEM_COST_SQL = """
SELECT id, restaurant_id, item_id, unit_cost
FROM (
    SELECT ic.*, ROW_NUMBER() OVER (
        PARTITION BY restaurant_id, item_id ORDER BY effective_at DESC, id DESC
    ) AS cost_rank
    FROM item_costs ic
    WHERE ic.restaurant_id = :restaurant_id
) ranked_costs
WHERE cost_rank = 1
"""

_LABOR_SQL = """
WITH events AS (
    SELECT e.restaurant_id,
           e.id AS employee_id,
           e.pay_rate,
           ts.event_at,
           ts.event_type,
           LAG(ts.event_at) OVER (
               PARTITION BY ts.employee_id ORDER BY ts.event_at, ts.id
           ) AS previous_event_at
    FROM timesheets ts
    JOIN employees e ON e.id = ts.employee_id
    WHERE e.restaurant_id = :restaurant_id
), work_periods AS (
    SELECT restaurant_id, employee_id, pay_rate,
           event_at::date AS business_date,
           EXTRACT(EPOCH FROM (event_at - previous_event_at)) / 3600.0 AS hours
    FROM events
    WHERE event_type = 'clock_out' AND previous_event_at IS NOT NULL
)
SELECT restaurant_id, business_date,
       SUM(hours) AS labor_hours,
       SUM(hours * pay_rate) AS labor_cost
FROM work_periods
GROUP BY restaurant_id, business_date
"""

_SALES_SQL = """
SELECT restaurant_id, business_date,
       SUM(net_price) AS sales,
       COUNT(DISTINCT customer_receipt_id) AS receipt_count
FROM customer_receipt_items cri
JOIN customer_receipts cr ON cr.id = cri.customer_receipt_id
WHERE cr.business_date BETWEEN :start_date AND :end_date
  AND cr.restaurant_id = :restaurant_id
GROUP BY restaurant_id, business_date
"""

_ACTUAL_USAGE_SQL = """
SELECT restaurant_id, occurred_at::date AS business_date, item_id,
               SUM(CASE WHEN transaction_type = 'sale_usage' THEN -quantity_delta
                        WHEN transaction_type = 'waste' THEN ABS(quantity_delta)
                        ELSE 0 END) AS consumed_quantity,
       SUM(CASE WHEN transaction_type = 'waste' THEN ABS(quantity_delta) ELSE 0 END) AS waste_quantity,
       SUM(CASE WHEN transaction_type = 'count_adjustment' THEN ABS(quantity_delta) ELSE 0 END) AS adjustment_quantity
FROM item_transactions
WHERE occurred_at::date BETWEEN :start_date AND :end_date
  AND transaction_type IN ('sale_usage', 'waste', 'count_adjustment')
  AND restaurant_id = :restaurant_id
GROUP BY restaurant_id, occurred_at::date, item_id
"""


async def recurring_non_compliance(session: AsyncSession) -> list[dict]:
    """Find recurring waste/adjustment reasons across restaurants."""
    return await _rows(
        session,
        """
        SELECT reason,
               COUNT(*) AS occurrences,
               COUNT(DISTINCT restaurant_id) AS locations_affected,
               MIN(occurred_at)::date AS first_seen,
               MAX(occurred_at)::date AS last_seen
        FROM item_transactions
        WHERE transaction_type IN ('waste', 'count_adjustment') AND reason IS NOT NULL
          AND restaurant_id = :restaurant_id
        GROUP BY reason
        HAVING COUNT(*) > 1
        ORDER BY occurrences DESC, locations_affected DESC, reason
        """,
    )


async def stock_variance(session: AsyncSession) -> list[dict]:
    return await _rows(
        session,
        """
        SELECT ic.restaurant_id, r.name AS restaurant_name, ic.count_number,
               ic.counted_at::date AS business_date, it.name AS item_name,
               icl.system_quantity, icl.counted_quantity,
               (icl.counted_quantity - icl.system_quantity) AS variance
        FROM inventory_count_lines icl
        JOIN inventory_counts ic ON ic.id = icl.inventory_count_id
        JOIN restaurants r ON r.id = ic.restaurant_id
        JOIN items it ON it.id = icl.item_id
        WHERE (icl.counted_quantity - icl.system_quantity) <> 0
          AND ic.restaurant_id = :restaurant_id
        ORDER BY ic.counted_at DESC NULLS LAST,
                 (icl.counted_quantity - icl.system_quantity)
        """,
    )


async def actual_vs_theoretical_usage(
    session: AsyncSession, start: date | None, end: date | None
) -> list[dict]:
    start_date, end_date = _date_range(start, end)
    return await _rows(
        session,
        f"""
        WITH sales_theoretical AS (
            SELECT cr.restaurant_id, cr.business_date, ri.item_id,
                   SUM(cri.quantity * ri.quantity) AS theoretical_quantity
            FROM customer_receipt_items cri
            JOIN customer_receipts cr ON cr.id = cri.customer_receipt_id
            JOIN recipes rec ON rec.id = cri.recipe_id
            JOIN recipe_items ri ON ri.recipe_id = rec.id
            WHERE cr.business_date BETWEEN :start_date AND :end_date
              AND cr.restaurant_id = :restaurant_id
            GROUP BY cr.restaurant_id, cr.business_date, ri.item_id
        ), actual_usage AS (
            SELECT restaurant_id, occurred_at::date AS business_date, item_id,
                   SUM(-quantity_delta) AS actual_quantity
            FROM item_transactions
            WHERE transaction_type = 'sale_usage'
              AND occurred_at::date BETWEEN :start_date AND :end_date
              AND restaurant_id = :restaurant_id
            GROUP BY restaurant_id, occurred_at::date, item_id
        )
        SELECT COALESCE(st.restaurant_id, au.restaurant_id) AS restaurant_id,
        COALESCE(st.business_date, au.business_date) AS business_date,
        COALESCE(st.item_id, au.item_id) AS item_id,
        it.name AS item_name, it.base_unit AS unit,
        COALESCE(st.theoretical_quantity, 0) AS theoretical_quantity,
        COALESCE(au.actual_quantity, 0) AS actual_quantity,
        COALESCE(au.actual_quantity, 0) - COALESCE(st.theoretical_quantity, 0) AS variance_quantity
        FROM sales_theoretical st
        FULL OUTER JOIN actual_usage au
          ON au.restaurant_id = st.restaurant_id
         AND au.business_date = st.business_date
         AND au.item_id = st.item_id
        JOIN items it ON it.id = COALESCE(st.item_id, au.item_id)
        ORDER BY business_date, item_name
        """,
        {"start_date": start_date, "end_date": end_date},
    )


async def waste_and_leakage(
    session: AsyncSession, start: date | None, end: date | None
) -> list[dict]:
    start_date, end_date = _date_range(start, end)
    return await _rows(
        session,
        f"""
        SELECT t.restaurant_id, r.name AS restaurant_name, t.item_id, i.name AS item_name,
               SUM(CASE WHEN t.transaction_type = 'waste' THEN ABS(t.quantity_delta) ELSE 0 END) AS waste_quantity,
               SUM(CASE WHEN t.transaction_type = 'count_adjustment' AND t.quantity_delta < 0
                        THEN ABS(t.quantity_delta) ELSE 0 END) AS leakage_quantity,
               COUNT(*) FILTER (WHERE t.transaction_type = 'waste') AS waste_events,
               ARRAY_AGG(t.reason) FILTER (WHERE t.reason IS NOT NULL) AS reasons
        FROM item_transactions t
        JOIN restaurants r ON r.id = t.restaurant_id
        JOIN items i ON i.id = t.item_id
        WHERE t.occurred_at::date BETWEEN :start_date AND :end_date
          AND t.transaction_type IN ('waste', 'count_adjustment')
          AND t.restaurant_id = :restaurant_id
        GROUP BY t.restaurant_id, r.name, t.item_id, i.name
        ORDER BY 2 + 1 DESC
        """,
        {"start_date": start_date, "end_date": end_date},
    )


async def operational_health_scores(session: AsyncSession) -> list[dict]:
    return await _rows(
        session,
        f"""
        WITH costs AS ({_ITEM_COST_SQL}),
        waste AS (
            SELECT it.restaurant_id,
                   SUM(ABS(it.quantity_delta) * COALESCE(costs.unit_cost, 0)) AS waste_value
            FROM item_transactions
            AS it
            LEFT JOIN costs ON costs.restaurant_id = it.restaurant_id
                           AND costs.item_id = it.item_id
            WHERE it.transaction_type = 'waste'
            GROUP BY it.restaurant_id
        ), variance AS (
            SELECT ic.restaurant_id,
                   SUM(ABS(icl.counted_quantity - icl.system_quantity)) AS variance_units,
                   COUNT(*) FILTER (
                       WHERE (icl.counted_quantity - icl.system_quantity) <> 0
                   ) AS variance_lines
            FROM inventory_count_lines icl
            JOIN inventory_counts ic ON ic.id = icl.inventory_count_id
            GROUP BY ic.restaurant_id
        ), sales AS (
            SELECT cr.restaurant_id, SUM(cri.net_price) AS sales
            FROM customer_receipt_items cri
            JOIN customer_receipts cr ON cr.id = cri.customer_receipt_id
            GROUP BY cr.restaurant_id
        )
        SELECT r.id AS restaurant_id, r.name AS restaurant_name,
               COALESCE(s.sales, 0) AS sales,
               COALESCE(w.waste_value, 0) AS waste_value,
               COALESCE(v.variance_units, 0) AS variance_units,
               CASE WHEN COALESCE(s.sales, 0) = 0 THEN 0
                    ELSE w.waste_value / s.sales END AS waste_ratio,
               GREATEST(0, 100 - LEAST(30, COALESCE((w.waste_value / NULLIF(s.sales, 0)) * 500, 0))
                            - LEAST(20, COALESCE(v.variance_lines, 0) * 2)) AS health_score,
               CASE WHEN COALESCE(w.waste_value, 0) + COALESCE(v.variance_units, 0) = 0
                    THEN 'healthy' WHEN GREATEST(0, 100 - LEAST(30, COALESCE((w.waste_value / NULLIF(s.sales, 0)) * 500, 0))
                            - LEAST(20, COALESCE(v.variance_lines, 0) * 2)) >= 80 THEN 'healthy'
                    WHEN GREATEST(0, 100 - LEAST(30, (w.waste_value / NULLIF(s.sales, 0)) * 500)
                            - LEAST(20, COALESCE(v.variance_lines, 0) * 2)) >= 60 THEN 'needs_attention'
                    ELSE 'critical' END AS status
        FROM restaurants r
        LEFT JOIN sales s ON s.restaurant_id = r.id
        LEFT JOIN waste w ON w.restaurant_id = r.id
        LEFT JOIN variance v ON v.restaurant_id = r.id
        WHERE r.id = :restaurant_id
        ORDER BY health_score DESC
        """,
    )


async def outlet_rankings(session: AsyncSession) -> list[dict]:
    rows = await operational_health_scores(session)
    return [
        {**row, "rank": index}
        for index, row in enumerate(sorted(rows, key=lambda item: item.get("health_score") or 0, reverse=True), 1)
    ]


async def regional_and_company_report(session: AsyncSession) -> list[dict]:
    """Return the active restaurant. Company totals require a company scope."""
    rows = await operational_health_scores(session)
    return [{**row, "region": None} for row in rows]


async def cross_location_problems(session: AsyncSession) -> list[dict]:
    rows = await recurring_non_compliance(session)
    return [row for row in rows if row.get("locations_affected", 0) > 1]


async def corrective_actions(session: AsyncSession) -> list[dict]:
    return await _rows(
        session,
        """
        SELECT ca.id AS action_id, run.restaurant_id, r.name AS restaurant_name,
               run.outlet, ca.title, ca.owner_employee, ca.owner_role, ca.due_at,
               ca.status, ca.closed_at, ca.closed_by,
               ca.status = 'verified_closed' AS confirmed_closed
        FROM inventory_corrective_actions ca
        JOIN inventory_checklist_runs run ON run.id = ca.checklist_run_id
        JOIN restaurants r ON r.id = run.restaurant_id
        WHERE run.restaurant_id = :restaurant_id
        ORDER BY ca.due_at NULLS LAST, ca.id
        """,
    )


async def weekly_management_report(
    session: AsyncSession, start: date | None, end: date | None
) -> list[dict]:
    start_date, end_date = _date_range(start, end)
    values = {"start_date": start_date, "end_date": end_date}
    sales = await _rows(session, f"WITH period AS ({_SALES_SQL}) SELECT restaurant_id, business_date, sales, receipt_count FROM period", values)
    usage = await _rows(session, _ACTUAL_USAGE_SQL, values)
    labor = await _rows(session, _LABOR_SQL, values)

    sales_by_key = {(row["restaurant_id"], row["business_date"]): row for row in sales}
    usage_by_key = {(row["restaurant_id"], row["business_date"]): row for row in usage}
    labor_by_key = {(row["restaurant_id"], row["business_date"]): row for row in labor}
    keys = sorted(set(sales_by_key) | set(usage_by_key) | set(labor_by_key))
    return [
        {
            "restaurant_id": key[0],
            "business_date": key[1],
            "sales": sales_by_key.get(key, {}).get("sales", Decimal("0")),
            "receipt_count": sales_by_key.get(key, {}).get("receipt_count", 0),
            "food_usage_units": usage_by_key.get(key, {}).get("consumed_quantity", Decimal("0")),
            "labor_cost": labor_by_key.get(key, {}).get("labor_cost", Decimal("0")),
        }
        for key in keys
    ]


async def operational_performance_answer(session: AsyncSession, question: str) -> dict:
    scores = await operational_health_scores(session)
    variances = await stock_variance(session)
    problems = await cross_location_problems(session)
    answer = (
        f"Found {len(scores)} locations, {len(variances)} stock variances, and "
        f"{len(problems)} recurring cross-location issues."
    )
    if scores:
        best = max(scores, key=lambda row: row.get("health_score") or 0)
        answer += f" {best.get('restaurant_name')} has the strongest health score ({best.get('health_score')})."
    return {
        "question": question,
        "answer": answer,
        "locations": scores,
        "recurring_problems": problems,
        "stock_variances": variances[:25],
    }


async def pos_data_connections(session: AsyncSession) -> list[dict]:
    return await _rows(
        session,
        """
        SELECT r.id AS restaurant_id, r.name AS restaurant_name,
               COUNT(cr.id) AS receipt_count, MAX(cr.closed_at) AS last_activity_at
        FROM restaurants r
        LEFT JOIN customer_receipts cr ON cr.restaurant_id = r.id
        WHERE r.id = :restaurant_id
        GROUP BY r.id, r.name
        ORDER BY r.name
        """,
    )


async def price_movements(session: AsyncSession, only_alerts: bool = False) -> list[dict]:
    threshold_sql = (
        "AND ((unit_cost - previous_cost) / NULLIF(previous_cost, 0) * 100) >= :threshold"
        if only_alerts else ""
    )
    return await _rows(
        session,
        f"""
        WITH priced AS (
            SELECT ic.restaurant_id, ic.item_id, ic.unit_cost, ic.effective_at,
                   i.name AS item_name,
                   LAG(ic.unit_cost) OVER (
                       PARTITION BY ic.restaurant_id, ic.item_id ORDER BY ic.effective_at, ic.id
                   ) AS previous_cost
            FROM item_costs ic
            JOIN items i ON i.id = ic.item_id
            WHERE ic.restaurant_id = :restaurant_id
        )
        SELECT restaurant_id, item_id, item_name, previous_cost, unit_cost,
               ((unit_cost - previous_cost) / NULLIF(previous_cost, 0) * 100) AS change_pct,
               effective_at
        FROM priced
        WHERE previous_cost IS NOT NULL AND unit_cost > previous_cost {threshold_sql}
        ORDER BY change_pct DESC
        """,
        {"threshold": 5.0} if only_alerts else {},
    )


async def unexpected_price_increases(session: AsyncSession) -> list[dict]:
    return await price_movements(session, only_alerts=True)


async def opening_closing_inventory(
    session: AsyncSession, start: date | None, end: date | None
) -> list[dict]:
    start_date, end_date = _date_range(start, end)
    return await _rows(
        session,
        f"""
        WITH costs AS ({_ITEM_COST_SQL}), balances AS (
            SELECT restaurant_id, item_id,
                   SUM(quantity_delta) FILTER (WHERE occurred_at::date < :start_date) AS opening_quantity,
                   SUM(quantity_delta) FILTER (WHERE occurred_at::date <= :end_date) AS closing_quantity
            FROM item_transactions
            WHERE restaurant_id = :restaurant_id
            GROUP BY restaurant_id, item_id
        )
        SELECT b.restaurant_id, b.item_id, i.name AS item_name, i.base_unit AS unit,
               COALESCE(b.opening_quantity, 0) AS opening_quantity,
               COALESCE(b.opening_quantity, 0) * COALESCE(c.unit_cost, 0) AS opening_value,
               COALESCE(b.closing_quantity, 0) AS closing_quantity,
               COALESCE(b.closing_quantity, 0) * COALESCE(c.unit_cost, 0) AS closing_value
        FROM balances b
        JOIN items i ON i.id = b.item_id
        LEFT JOIN costs c ON c.restaurant_id = b.restaurant_id AND c.item_id = b.item_id
        ORDER BY b.restaurant_id, i.name
        """,
        {"start_date": start_date, "end_date": end_date},
    )


async def inventory_value_change(
    session: AsyncSession, start: date | None, end: date | None
) -> list[dict]:
    rows = await opening_closing_inventory(session, start, end)
    return [{**row, "value_change": row["closing_value"] - row["opening_value"]} for row in rows]


async def purchased_used_remaining(
    session: AsyncSession, start: date | None, end: date | None
) -> list[dict]:
    start_date, end_date = _date_range(start, end)
    return await _rows(
        session,
        f"""
        WITH movements AS (
            SELECT restaurant_id, item_id,
                   SUM(quantity_delta) FILTER (WHERE transaction_type = 'purchase') AS purchased_quantity,
                   SUM(-quantity_delta) FILTER (WHERE transaction_type = 'sale_usage') AS used_quantity,
                   SUM(quantity_delta) FILTER (WHERE transaction_type = 'return') AS returned_quantity
            FROM item_transactions
            WHERE occurred_at::date BETWEEN :start_date AND :end_date
              AND restaurant_id = :restaurant_id
            GROUP BY restaurant_id, item_id
        ), current_stock AS (
            SELECT restaurant_id, item_id, quantity FROM item_stock
        )
        SELECT m.restaurant_id, m.item_id, i.name AS item_name, i.base_unit AS unit,
               COALESCE(m.purchased_quantity, 0) AS purchased_quantity,
               COALESCE(m.used_quantity, 0) AS used_quantity,
               COALESCE(m.returned_quantity, 0) AS returned_quantity,
               COALESCE(cs.quantity, 0) AS remaining_quantity,
               COALESCE(m.purchased_quantity, 0) - COALESCE(m.used_quantity, 0)
                 + COALESCE(m.returned_quantity, 0) AS period_remaining_quantity
        FROM movements m
        JOIN items i ON i.id = m.item_id
        LEFT JOIN current_stock cs ON cs.restaurant_id = m.restaurant_id AND cs.item_id = m.item_id
        ORDER BY m.restaurant_id, i.name
        """,
        {"start_date": start_date, "end_date": end_date},
    )


async def discrepancies_and_waste(
    session: AsyncSession, start: date | None, end: date | None
) -> list[dict]:
    start_date, end_date = _date_range(start, end)
    return await _rows(
        session,
        f"""
        WITH variance AS (
            SELECT ic.restaurant_id, icl.item_id,
                   SUM(icl.counted_quantity - icl.system_quantity) AS variance_quantity
            FROM inventory_count_lines icl
            JOIN inventory_counts ic ON ic.id = icl.inventory_count_id
            WHERE ic.counted_at::date BETWEEN :start_date AND :end_date
              AND ic.restaurant_id = :restaurant_id
            GROUP BY ic.restaurant_id, icl.item_id
        ), waste AS (
            SELECT restaurant_id, item_id, SUM(ABS(quantity_delta)) AS waste_quantity
            FROM item_transactions
            WHERE transaction_type = 'waste'
              AND occurred_at::date BETWEEN :start_date AND :end_date
              AND restaurant_id = :restaurant_id
            GROUP BY restaurant_id, item_id
        )
        SELECT COALESCE(v.restaurant_id, w.restaurant_id) AS restaurant_id,
               COALESCE(v.item_id, w.item_id) AS item_id, i.name AS item_name,
               COALESCE(v.variance_quantity, 0) AS variance_quantity,
               COALESCE(w.waste_quantity, 0) AS waste_quantity
        FROM variance v
        FULL OUTER JOIN waste w ON w.restaurant_id = v.restaurant_id AND w.item_id = v.item_id
        JOIN items i ON i.id = COALESCE(v.item_id, w.item_id)
        ORDER BY ABS(COALESCE(v.variance_quantity, 0)) + COALESCE(w.waste_quantity, 0) DESC
        """,
        {"start_date": start_date, "end_date": end_date},
    )


async def daily_controllable_pnl(
    session: AsyncSession, start: date | None, end: date | None
) -> list[dict]:
    start_date, end_date = _date_range(start, end)
    values = {"start_date": start_date, "end_date": end_date}
    sales = await _rows(
        session,
        f"WITH period AS ({_SALES_SQL}) SELECT restaurant_id, business_date, sales FROM period",
        values,
    )
    food = await food_cost(session, start_date, end_date, actual=True)
    labor = await _rows(session, _LABOR_SQL, values)
    keys = {(row["restaurant_id"], row["business_date"]) for row in sales + food + labor}
    sales_map = {(row["restaurant_id"], row["business_date"]): row for row in sales}
    food_map = {(row["restaurant_id"], row["business_date"]): row for row in food}
    labor_map = {(row["restaurant_id"], row["business_date"]): row for row in labor}
    return [
        {
            "restaurant_id": key[0],
            "business_date": key[1],
            "sales": sales_map.get(key, {}).get("sales", Decimal("0")),
            "food_cost": food_map.get(key, {}).get("food_cost", Decimal("0")),
            "labor_cost": labor_map.get(key, {}).get("labor_cost", Decimal("0")),
        }
        for key in sorted(keys)
    ]


async def daily_labor(
    session: AsyncSession, start: date | None, end: date | None
) -> list[dict]:
    start_date, end_date = _date_range(start, end)
    return await _rows(
        session,
        f"""
        WITH labor AS ({_LABOR_SQL})
        SELECT restaurant_id, business_date, labor_hours, labor_cost
        FROM labor
        WHERE business_date BETWEEN :start_date AND :end_date
          AND restaurant_id = :restaurant_id
        ORDER BY business_date
        """,
        {"start_date": start_date, "end_date": end_date},
    )


async def daily_sales(session: AsyncSession, start: date | None, end: date | None) -> list[dict]:
    start_date, end_date = _date_range(start, end)
    return await _rows(
        session,
        f"WITH period AS ({_SALES_SQL}) SELECT restaurant_id, business_date, sales, receipt_count FROM period ORDER BY business_date",
        {"start_date": start_date, "end_date": end_date},
    )


async def food_cost(
    session: AsyncSession, start: date | None, end: date | None, actual: bool
) -> list[dict]:
    start_date, end_date = _date_range(start, end)
    values = {"start_date": start_date, "end_date": end_date}
    if actual:
        usage_sql = """
            SELECT restaurant_id, occurred_at::date AS business_date, item_id,
                   SUM(-quantity_delta) AS quantity
            FROM item_transactions
            WHERE transaction_type = 'sale_usage'
              AND occurred_at::date BETWEEN :start_date AND :end_date
              AND restaurant_id = :restaurant_id
            GROUP BY restaurant_id, occurred_at::date, item_id
        """
    else:
        usage_sql = """
            SELECT cr.restaurant_id, cr.business_date, ri.item_id,
                   SUM(cri.quantity * ri.quantity) AS quantity
            FROM customer_receipt_items cri
            JOIN customer_receipts cr ON cr.id = cri.customer_receipt_id
            JOIN recipes rec ON rec.id = cri.recipe_id
            JOIN recipe_items ri ON ri.recipe_id = rec.id
            WHERE cr.business_date BETWEEN :start_date AND :end_date
              AND cr.restaurant_id = :restaurant_id
            GROUP BY cr.restaurant_id, cr.business_date, ri.item_id
        """
    return await _rows(
        session,
        f"""
        WITH costs AS ({_ITEM_COST_SQL}), usage AS ({usage_sql})
        SELECT u.restaurant_id, u.business_date,
               SUM(u.quantity * COALESCE(c.unit_cost, 0)) AS food_cost
        FROM usage u
        LEFT JOIN costs c ON c.restaurant_id = u.restaurant_id AND c.item_id = u.item_id
        GROUP BY u.restaurant_id, u.business_date
        ORDER BY u.business_date
        """,
        values,
    )


async def food_usage(session: AsyncSession, start: date | None, end: date | None) -> list[dict]:
    start_date, end_date = _date_range(start, end)
    return await _rows(
        session,
        f"""
        SELECT restaurant_id, item_id, i.name AS item_name, i.base_unit AS unit,
               SUM(quantity_delta) FILTER (WHERE transaction_type = 'purchase') AS purchased_quantity,
               SUM(-quantity_delta) FILTER (WHERE transaction_type = 'sale_usage') AS consumed_quantity,
               SUM(ABS(quantity_delta)) FILTER (WHERE transaction_type = 'waste') AS waste_quantity
        FROM item_transactions t
        JOIN items i ON i.id = t.item_id
        WHERE occurred_at::date BETWEEN :start_date AND :end_date
          AND restaurant_id = :restaurant_id
        GROUP BY restaurant_id, item_id, i.name, i.base_unit
        ORDER BY i.name
        """,
        {"start_date": start_date, "end_date": end_date},
    )


async def inventory_purchasing_analysis(session: AsyncSession) -> list[dict]:
    return await _rows(
        session,
        f"""
        WITH costs AS ({_ITEM_COST_SQL}), purchases AS (
            SELECT inv.restaurant_id, ii.item_id, SUM(ii.quantity) AS purchased_quantity,
                   SUM(ii.line_total) AS purchase_spend
            FROM invoice_items ii JOIN invoices inv ON inv.id = ii.invoice_id
            GROUP BY inv.restaurant_id, ii.item_id
        )
        SELECT s.restaurant_id, r.name AS restaurant_name, s.item_id, i.name AS item_name,
               i.base_unit AS unit, s.quantity AS stock_quantity, s.par_quantity,
               COALESCE(c.unit_cost, 0) AS unit_cost, s.quantity * COALESCE(c.unit_cost, 0) AS inventory_value,
               COALESCE(p.purchased_quantity, 0) AS purchased_quantity,
               COALESCE(p.purchase_spend, 0) AS purchase_spend
        FROM item_stock s
        JOIN restaurants r ON r.id = s.restaurant_id
        JOIN items i ON i.id = s.item_id
        LEFT JOIN costs c ON c.restaurant_id = s.restaurant_id AND c.item_id = s.item_id
        LEFT JOIN purchases p ON p.restaurant_id = s.restaurant_id AND p.item_id = s.item_id
        WHERE s.restaurant_id = :restaurant_id
        ORDER BY inventory_value DESC
        """,
    )


async def category_budgets(session: AsyncSession) -> list[dict]:
    return [unsupported_report("category budgets")]


async def budget_vs_actual(session: AsyncSession) -> list[dict]:
    return [unsupported_report("budget versus actual spending")]


async def cost_percentages(session: AsyncSession, start: date | None, end: date | None) -> list[dict]:
    start_date, end_date = _date_range(start, end)
    values = {"start_date": start_date, "end_date": end_date}
    pnl = await daily_controllable_pnl(session, start_date, end_date)
    by_key = {}
    for row in pnl:
        key = (row["restaurant_id"], row["business_date"])
        target = by_key.setdefault(key, {"sales": Decimal("0"), "food_cost": Decimal("0"), "labor_cost": Decimal("0")})
        for field in target:
            target[field] += row.get(field) or Decimal("0")
    return [
        {
            "restaurant_id": key[0], "business_date": key[1], **metrics,
            "food_cost_pct": (metrics["food_cost"] / metrics["sales"] * 100) if metrics["sales"] else 0,
            "labor_cost_pct": (metrics["labor_cost"] / metrics["sales"] * 100) if metrics["sales"] else 0,
            "prime_cost_pct": ((metrics["food_cost"] + metrics["labor_cost"]) / metrics["sales"] * 100) if metrics["sales"] else 0,
        }
        for key, metrics in by_key.items()
    ]


async def sales_comparisons(session: AsyncSession) -> list[dict]:
    return await _rows(
        session,
        """
        WITH weekly AS (
            SELECT cr.restaurant_id, DATE_TRUNC('week', cr.business_date)::date AS week_start,
                   SUM(cri.net_price) AS sales
            FROM customer_receipt_items cri JOIN customer_receipts cr ON cr.id = cri.customer_receipt_id
            WHERE cr.restaurant_id = :restaurant_id
            GROUP BY cr.restaurant_id, DATE_TRUNC('week', cr.business_date)
        ), lagged AS (
            SELECT restaurant_id, week_start, sales,
                   LAG(sales) OVER (PARTITION BY restaurant_id ORDER BY week_start) AS previous_week_sales
            FROM weekly
        ), annual AS (
            SELECT restaurant_id, EXTRACT(YEAR FROM business_date)::int AS year,
                   SUM(cri.net_price) AS sales
            FROM customer_receipt_items cri JOIN customer_receipts cr ON cr.id = cri.customer_receipt_id
            WHERE cr.restaurant_id = :restaurant_id
            GROUP BY cr.restaurant_id, EXTRACT(YEAR FROM cr.business_date)
        ), annual_lagged AS (
            SELECT restaurant_id, year, sales,
                   LAG(sales) OVER (PARTITION BY restaurant_id ORDER BY year) AS previous_year_sales
            FROM annual
        )
        SELECT w.restaurant_id, w.week_start, w.sales, w.previous_week_sales,
               (w.sales - w.previous_week_sales) / NULLIF(w.previous_week_sales, 0) * 100 AS week_over_week_pct,
               y.sales AS year_to_date_sales, y.previous_year_sales AS prior_year_sales,
               (y.sales - y.previous_year_sales) / NULLIF(y.previous_year_sales, 0) * 100 AS year_over_year_pct
        FROM lagged w
        LEFT JOIN annual_lagged y ON y.restaurant_id = w.restaurant_id AND y.year = EXTRACT(YEAR FROM w.week_start)
        ORDER BY w.week_start
        """,
    )


async def sales_mix(session: AsyncSession, start: date | None, end: date | None) -> list[dict]:
    start_date, end_date = _date_range(start, end)
    return await _rows(
        session,
        """
        WITH sales AS (
            SELECT cr.restaurant_id, cri.recipe_id, rec.name AS dish_name, rec.category,
                   SUM(cri.quantity) AS quantity, SUM(cri.net_price) AS net_sales,
                   SUM(SUM(cri.net_price)) OVER (PARTITION BY cr.restaurant_id) AS location_sales
            FROM customer_receipt_items cri
            JOIN customer_receipts cr ON cr.id = cri.customer_receipt_id
            JOIN recipes rec ON rec.id = cri.recipe_id
            WHERE cr.business_date BETWEEN :start_date AND :end_date
              AND cr.restaurant_id = :restaurant_id
            GROUP BY cr.restaurant_id, cri.recipe_id, rec.name, rec.category
        )
        SELECT restaurant_id, recipe_id, dish_name, category, quantity, net_sales,
               net_sales / NULLIF(location_sales, 0) * 100 AS sales_mix_pct
        FROM sales
        ORDER BY net_sales DESC
        """,
        {"start_date": start_date, "end_date": end_date},
    )


async def dish_profitability(session: AsyncSession, start: date | None, end: date | None) -> list[dict]:
    start_date, end_date = _date_range(start, end)
    return await _rows(
        session,
        f"""
        WITH costs AS ({_ITEM_COST_SQL}), dish_cost AS (
            SELECT rec.id AS recipe_id, rec.restaurant_id,
                   SUM(ri.quantity * COALESCE(c.unit_cost, 0)) AS theoretical_cost
            FROM recipes rec JOIN recipe_items ri ON ri.recipe_id = rec.id
            LEFT JOIN costs c ON c.restaurant_id = rec.restaurant_id AND c.item_id = ri.item_id
            GROUP BY rec.id, rec.restaurant_id
        ), sales AS (
            SELECT cr.restaurant_id, cri.recipe_id, rec.name AS dish_name, rec.category, rec.price,
                   SUM(cri.quantity) AS quantity, SUM(cri.net_price) AS net_sales,
                   SUM(cri.quantity * dc.theoretical_cost) AS theoretical_cost
            FROM customer_receipt_items cri
            JOIN customer_receipts cr ON cr.id = cri.customer_receipt_id
            JOIN recipes rec ON rec.id = cri.recipe_id
            JOIN dish_cost dc ON dc.recipe_id = cri.recipe_id AND dc.restaurant_id = cr.restaurant_id
            WHERE cr.business_date BETWEEN :start_date AND :end_date
              AND cr.restaurant_id = :restaurant_id
            GROUP BY cr.restaurant_id, cri.recipe_id, rec.name, rec.category, rec.price
        )
        SELECT restaurant_id, recipe_id, dish_name, category, price, quantity, net_sales, theoretical_cost,
               net_sales - theoretical_cost AS contribution_margin,
               (net_sales - theoretical_cost) / NULLIF(net_sales, 0) * 100 AS margin_pct
        FROM sales
        ORDER BY contribution_margin DESC
        """,
        {"start_date": start_date, "end_date": end_date},
    )


async def dish_insights(
    session: AsyncSession,
    start: date | None,
    end: date | None,
    insight_type: str,
    min_quantity: Decimal | float = 10,
    max_margin_pct: Decimal | float = 30,
) -> list[dict]:
    rows = await dish_profitability(session, start, end)
    if insight_type == "best_selling":
        return [row for row in rows if (row.get("margin_pct") or 0) >= 40][:25]
    if insight_type == "popular_low_margin":
        return [
            row for row in rows
            if (row.get("quantity") or 0) >= min_quantity and (row.get("margin_pct") or 0) < max_margin_pct
        ]
    if insight_type == "low_selling":
        if not rows:
            return []
        quantities = sorted(row.get("quantity") or 0 for row in rows)
        cutoff = quantities[max(0, len(quantities) // 4 - 1)]
        return [row for row in rows if (row.get("quantity") or 0) <= cutoff]
    raise ValueError("Unknown dish insight type")


async def ingredient_price_impact(session: AsyncSession, start: date | None, end: date | None) -> list[dict]:
    start_date, end_date = _date_range(start, end)
    return await _rows(
        session,
        f"""
        WITH price_changes AS (
            SELECT restaurant_id, item_id,
                   LAG(unit_cost) OVER (PARTITION BY restaurant_id, item_id ORDER BY effective_at, id) AS previous_cost,
                   unit_cost AS new_cost
            FROM item_costs
            WHERE restaurant_id = :restaurant_id
        ), usage AS (
            SELECT cr.restaurant_id, ri.item_id, SUM(cri.quantity * ri.quantity) AS units_used
            FROM customer_receipt_items cri
            JOIN customer_receipts cr ON cr.id = cri.customer_receipt_id
            JOIN recipes rec ON rec.id = cri.recipe_id
            JOIN recipe_items ri ON ri.recipe_id = rec.id
            WHERE cr.business_date BETWEEN :start_date AND :end_date
              AND cr.restaurant_id = :restaurant_id
            GROUP BY cr.restaurant_id, ri.item_id
        )
        SELECT pc.restaurant_id, pc.item_id, i.name AS item_name, pc.previous_cost, pc.new_cost,
               ((pc.new_cost - pc.previous_cost) / NULLIF(pc.previous_cost, 0) * 100) AS price_change_pct,
               COALESCE(u.units_used, 0) AS units_used,
               COALESCE(u.units_used, 0) * (pc.new_cost - pc.previous_cost) AS margin_impact
        FROM price_changes pc
        JOIN items i ON i.id = pc.item_id
        LEFT JOIN usage u ON u.restaurant_id = pc.restaurant_id AND u.item_id = pc.item_id
        WHERE pc.previous_cost IS NOT NULL AND pc.new_cost <> pc.previous_cost
        ORDER BY margin_impact
        """,
        {"start_date": start_date, "end_date": end_date},
    )


async def menu_pricing_recommendations(session: AsyncSession, start: date | None, end: date | None) -> list[dict]:
    rows = await dish_profitability(session, start, end)
    recommendations = []
    for row in rows:
        margin = row.get("margin_pct") or 0
        if margin < 20:
            action = "increase_price_or_recost_recipe"
        elif margin < 35:
            action = "test_price_increase"
        else:
            action = "maintain_price"
        recommendations.append({**row, "recommendation": action})
    return recommendations


async def consolidated_report(session: AsyncSession, start: date | None, end: date | None) -> dict:
    start_date, end_date = _date_range(start, end)
    return {
        "start_date": start_date,
        "end_date": end_date,
        "health": await regional_and_company_report(session),
        "daily_sales": await daily_sales(session, start_date, end_date),
        "cost_percentages": await cost_percentages(session, start_date, end_date),
        "sales_mix": await sales_mix(session, start_date, end_date),
    }


async def cost_performance_answer(session: AsyncSession, question: str) -> dict:
    impact = await ingredient_price_impact(session, None, None)
    margins = await dish_profitability(session, None, None)
    answer = (
        f"Analyzed {len(margins)} dishes and {len(impact)} ingredient price changes. "
        f"The largest negative ingredient impact is "
        f"{min(impact, key=lambda row: row.get('margin_impact') or 0).get('item_name')}" if impact else
        f"Analyzed {len(margins)} dishes; no ingredient price changes are available."
    )
    return {
        "question": question,
        "answer": answer,
        "menu_margins": margins[:25],
        "price_impacts": impact[:25],
    }


class PosReceiptItemImport(BaseModel):
    recipe_id: int
    quantity: Decimal = Field(gt=0)
    gross_price: Decimal = Field(ge=0)
    discount: Decimal = Field(default=Decimal("0"), ge=0)
    net_price: Decimal = Field(ge=0)


class PosReceiptImport(BaseModel):
    receipt_number: str
    business_date: date
    channel: str = Field(default="pos_import")
    closed_at: str | None = None
    items: list[PosReceiptItemImport] = Field(min_length=1)


async def import_pos_receipts(
    session: AsyncSession, receipts: list[PosReceiptImport], restaurant_id: int
) -> dict:
    imported = 0
    try:
        for receipt in receipts:
            existing = await session.execute(
                text("SELECT id FROM customer_receipts WHERE restaurant_id = :r AND receipt_number = :n"),
                {"r": restaurant_id, "n": receipt.receipt_number},
            )
            receipt_id = existing.scalar_one_or_none()
            if receipt_id is None:
                result = await session.execute(
                    text("""
                        INSERT INTO customer_receipts (restaurant_id, receipt_number, business_date, closed_at)
                        VALUES (:r, :n, :d, CAST(:closed_at AS TIMESTAMPTZ)) RETURNING id
                    """),
                    {"r": restaurant_id, "n": receipt.receipt_number, "d": receipt.business_date,
                     "closed_at": receipt.closed_at},
                )
                receipt_id = result.scalar_one()
            for item in receipt.items:
                owned_recipe = await session.execute(
                    text("SELECT 1 FROM recipes WHERE id = :recipe AND restaurant_id = :restaurant"),
                    {"recipe": item.recipe_id, "restaurant": restaurant_id},
                )
                if owned_recipe.scalar_one_or_none() is None:
                    raise ValueError(
                        f"Recipe {item.recipe_id} does not belong to restaurant {restaurant_id}"
                    )
                await session.execute(
                    text("""
                        INSERT INTO customer_receipt_items
                            (customer_receipt_id, recipe_id, quantity, gross_price, discount, net_price)
                        VALUES (:receipt, :recipe, :qty, :gross, :discount, :net)
                        ON CONFLICT (customer_receipt_id, recipe_id) DO UPDATE
                        SET quantity = EXCLUDED.quantity, gross_price = EXCLUDED.gross_price,
                            discount = EXCLUDED.discount, net_price = EXCLUDED.net_price
                    """),
                    {"receipt": receipt_id, "recipe": item.recipe_id, "qty": item.quantity,
                     "gross": item.gross_price, "discount": item.discount, "net": item.net_price},
                )
            imported += 1
        await session.commit()
        return {"imported": imported, "received": len(receipts), "source": "POS"}
    except Exception:
        await session.rollback()
        raise



async def import_pmix(
    session: AsyncSession, receipts: list[PosReceiptImport], restaurant_id: int
) -> dict:
    for receipt in receipts:
        receipt.channel = "pmix_import"
    result = await import_pos_receipts(session, receipts, restaurant_id)
    result["source"] = "PMIX"
    return result
