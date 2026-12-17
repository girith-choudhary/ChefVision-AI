import math
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.menu.schemas import (
    IngredientCreate,
    PriceImpactRequest,
    PurchaseLineCreate,
    RecipeCostingRequest,
    RecipeCreate,
    RecipeIngredientCreate,
)


async def _require_recipe(
    session: AsyncSession, recipe_id: int, restaurant_id: int
) -> None:
    exists = await session.scalar(
        text(
            "SELECT 1 FROM recipes WHERE id = :recipe_id "
            "AND restaurant_id = :restaurant_id"
        ),
        {"recipe_id": recipe_id, "restaurant_id": restaurant_id},
    )
    if exists is None:
        raise HTTPException(404, "Recipe not found")


MENU_ITEMS_FUNCTIONS = [
    "Recipe and prep-method library",
    "Recipe photos and videos",
    "Recipe photos and instructional videos",
    "Match supplier product names and SKUs to internal ingredients",
    "Ingredient units and conversion factors",
    "Ingredient master database",
    "Recipes and sub-recipes",
    "Prep recipes and finished-dish recipes",
    "Ingredient quantities and yield conversions",
    "Portion-level costing",
    "Cost per recipe and per serving",
    "Automatically updated ingredient costs",
    "Recipe cards for kitchen tablets",
    "Allergen tracking",
    "Prep and product labels",
    "AI-assisted ingredient matching and recipe costing",
]

MENU_COST_FUNCTIONS = [
    "Stock variance identification",
    "Theoretical usage compared with actual usage",
    "Record quantities, units, prices, taxes and charges",
    "Compare prices across suppliers",
    "Identify unexpected price increases",
    "Maintain product-level purchase price history",
    "Stock quantities and valuation",
    "Product prices updated from invoice data",
    "Portion-level costing",
    "Cost per recipe and per serving",
    "Automatically updated ingredient costs",
    "Recipe profitability analysis",
    "AI-assisted ingredient matching and recipe costing",
    "Actual food cost",
    "Theoretical food cost",
    "Actual versus theoretical ingredient usage",
    "Price movement reports",
    "Ingredient price alerts",
    "Food cost as a percentage of sales",
    "Prime cost tracking (food plus labor)",
    "Sales mix analysis",
    "Dish-level contribution and profitability analysis",
    "Identify best-selling and high-margin dishes",
    "Identify popular dishes with low margins",
    "Identify low-selling dishes",
    "Menu engineering matrix: Stars, Plow Horses, Puzzles and Dogs",
    "Assess the impact of ingredient price changes on menu margins",
    "Support menu pricing decisions",
]


def _row(result: Any) -> dict[str, Any] | None:
    row = result.mappings().first()
    return dict(row) if row else None


def _rows(result: Any) -> list[dict[str, Any]]:
    return [dict(row) for row in result.mappings()]


async def get_ingredients(
    session: AsyncSession, *, query: str | None = None, active_only: bool = False
) -> list[dict[str, Any]]:
    conditions = []
    params: dict[str, Any] = {}
    if query:
        conditions.append("LOWER(name) LIKE :query")
        params["query"] = f"%{query.lower()}%"
    if active_only:
        conditions.append("active = true")
    where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
    result = await session.execute(
        text(
            "SELECT id, name, category, base_unit, description, active "
            "FROM items" + where + " ORDER BY name"
        ),
        params,
    )
    return _rows(result)


async def create_ingredient(session: AsyncSession, payload: IngredientCreate) -> dict[str, Any]:
    result = await session.execute(
        text(
            "INSERT INTO items (name, category, base_unit, description, active) "
            "VALUES (:name, :category, :base_unit, :description, :active) "
            "RETURNING id, name, category, base_unit, description, active"
        ),
        payload.model_dump(),
    )
    await session.commit()
    row = _row(result)
    if not row:
        raise RuntimeError("Ingredient creation returned no row")
    return row


async def get_recipes(
    session: AsyncSession,
    *,
    restaurant_id: int,
    recipe_type: str | None = None,
    active_only: bool = True,
) -> list[dict[str, Any]]:
    conditions = ["restaurant_id = :restaurant_id"]
    params: dict[str, Any] = {"restaurant_id": restaurant_id}
    if active_only:
        conditions.append("active = true")
    if recipe_type == "prep":
        conditions.append("category IN ('prep', 'prep_recipe', 'sub_recipe')")
    elif recipe_type == "finished":
        conditions.append("category NOT IN ('prep', 'prep_recipe', 'sub_recipe') OR category IS NULL")
    result = await session.execute(
        text(
            "SELECT id, restaurant_id, name, category, price, active, created_at, updated_at "
            "FROM recipes WHERE " + " AND ".join(conditions) + " ORDER BY name"
        ),
        params,
    )
    rows = _rows(result)
    for row in rows:
        row["recipe_type"] = "prep" if row["category"] in {"prep", "prep_recipe", "sub_recipe"} else "finished"
    return rows


async def create_recipe(session: AsyncSession, payload: RecipeCreate, *, restaurant_id: int) -> dict[str, Any]:
    result = await session.execute(
        text(
            "INSERT INTO recipes (restaurant_id, name, category, price, active) "
            "VALUES (:restaurant_id, :name, :category, :price, :active) "
            "RETURNING id, restaurant_id, name, category, price, active, created_at, updated_at"
        ),
        {**payload.model_dump(), "restaurant_id": restaurant_id},
    )
    await session.commit()
    row = _row(result)
    if not row:
        raise RuntimeError("Recipe creation returned no row")
    return row


async def add_recipe_ingredient(
    session: AsyncSession,
    recipe_id: int,
    payload: RecipeIngredientCreate,
    *,
    restaurant_id: int,
) -> dict[str, Any]:
    await _require_recipe(session, recipe_id, restaurant_id)
    result = await session.execute(
        text(
            "INSERT INTO recipe_items (recipe_id, item_id, quantity) "
            "VALUES (:recipe_id, :item_id, :quantity) "
            "ON CONFLICT (recipe_id, item_id) DO UPDATE SET quantity = EXCLUDED.quantity, updated_at = CURRENT_TIMESTAMP "
            "RETURNING id, recipe_id, item_id, quantity, created_at, updated_at"
        ),
        {"recipe_id": recipe_id, "item_id": payload.item_id, "quantity": payload.quantity},
    )
    await session.commit()
    row = _row(result)
    if not row:
        raise RuntimeError("Recipe ingredient creation returned no row")
    return row


async def get_recipe_ingredients(
    session: AsyncSession, recipe_id: int, restaurant_id: int
) -> list[dict[str, Any]]:
    result = await session.execute(
        text(
            "SELECT ri.id, ri.item_id, i.name AS ingredient_name, i.base_unit, ri.quantity, ri.updated_at "
            "FROM recipe_items ri "
            "JOIN items i ON i.id = ri.item_id "
            "JOIN recipes r ON r.id = ri.recipe_id "
            "WHERE ri.recipe_id = :recipe_id AND r.restaurant_id = :restaurant_id "
            "ORDER BY i.name"
        ),
        {"recipe_id": recipe_id, "restaurant_id": restaurant_id},
    )
    return _rows(result)


async def get_recipe_cost_details(
    session: AsyncSession, recipe_id: int, restaurant_id: int
) -> dict[str, Any]:
    recipe = _row(
        await session.execute(
            text(
                "SELECT id, restaurant_id, name, category, price, active "
                "FROM recipes WHERE id = :id AND restaurant_id = :restaurant_id"
            ),
            {"id": recipe_id, "restaurant_id": restaurant_id},
        )
    )
    if not recipe:
        return {}
    rows = _rows(
        await session.execute(
            text(
                "SELECT ri.item_id, i.name AS ingredient_name, ri.quantity, i.base_unit, "
                "COALESCE(latest.unit_cost, 0) AS unit_cost "
                "FROM recipe_items ri "
                "JOIN items i ON i.id = ri.item_id "
                "LEFT JOIN LATERAL ("
                "  SELECT unit_cost FROM item_costs c WHERE c.item_id = ri.item_id "
                "  ORDER BY effective_at DESC LIMIT 1"
                ") latest ON true WHERE ri.recipe_id = :id"
            ),
            {"id": recipe_id},
        )
    )
    ingredient_cost = sum(Decimal(str(row["quantity"])) * Decimal(str(row["unit_cost"])) for row in rows)
    price = Decimal(str(recipe["price"]))
    portions = Decimal("1")
    cost_per_portion = ingredient_cost / portions
    food_cost_percent = float(cost_per_portion / price * 100) if price else None
    margin = price - cost_per_portion
    return {
        "recipe": recipe,
        "portions": float(portions),
        "ingredients": rows,
        "recipe_cost": float(ingredient_cost),
        "cost_per_portion": float(cost_per_portion),
        "price": float(price),
        "food_cost_percent": food_cost_percent,
        "contribution_margin": float(margin),
        "yield_conversions": [],
    }


async def get_recipe_costs(session: AsyncSession, restaurant_id: int) -> list[dict[str, Any]]:
    recipes = await get_recipes(session, restaurant_id=restaurant_id, active_only=False)
    output = []
    for recipe in recipes:
        details = await get_recipe_cost_details(
            session, int(recipe["id"]), restaurant_id
        )
        output.append(
            {
                "recipe_id": recipe["id"],
                "name": recipe["name"],
                "price": float(recipe["price"]),
                "recipe_cost": details.get("recipe_cost", 0),
                "cost_per_portion": details.get("cost_per_portion", 0),
                "food_cost_percent": details.get("food_cost_percent"),
                "contribution_margin": details.get("contribution_margin", 0),
            }
        )
    return output


async def get_ingredient_cost_history(session: AsyncSession, item_id: int | None = None) -> list[dict[str, Any]]:
    where = "WHERE c.item_id = :item_id" if item_id else ""
    params: dict[str, Any] = {"item_id": item_id} if item_id else {}
    result = await session.execute(
        text(
            "SELECT c.id, c.item_id, i.name AS item_name, c.supplier_id, s.name AS supplier_name, "
            "c.unit_cost, c.currency, c.effective_at, c.invoice_item_id "
            "FROM item_costs c JOIN items i ON i.id = c.item_id "
            "LEFT JOIN suppliers s ON s.id = c.supplier_id " + where + " ORDER BY c.item_id, c.effective_at DESC"
        ),
        params,
    )
    return _rows(result)


async def get_current_ingredient_costs(session: AsyncSession) -> list[dict[str, Any]]:
    result = await session.execute(
        text(
            "SELECT i.id, i.name, i.base_unit, c.unit_cost, c.currency, c.effective_at "
            "FROM items i LEFT JOIN LATERAL ("
            "  SELECT unit_cost, currency, effective_at FROM item_costs c "
            "  WHERE c.item_id = i.id ORDER BY effective_at DESC LIMIT 1"
            ") c ON true ORDER BY i.name"
        )
    )
    return _rows(result)


async def get_supplier_price_comparison(session: AsyncSession, item_id: int | None = None) -> list[dict[str, Any]]:
    where = "WHERE i.id = :item_id" if item_id else ""
    params: dict[str, Any] = {"item_id": item_id} if item_id else {}
    result = await session.execute(
        text(
            "SELECT i.id AS item_id, i.name AS item_name, s.id AS supplier_id, s.name AS supplier_name, "
            "sci.agreed_unit_cost, sci.currency "
            "FROM supplier_contract_items sci "
            "JOIN items i ON i.id = sci.item_id "
            "JOIN supplier_contracts sc ON sc.id = sci.supplier_contract_id "
            "JOIN suppliers s ON s.id = sc.supplier_id " + where + " ORDER BY i.name, sci.agreed_unit_cost"
        ),
        params,
    )
    rows = _rows(result)
    grouped: dict[int, dict[str, Any]] = {}
    for row in rows:
        key = int(row["item_id"])
        if key not in grouped:
            grouped[key] = {"item_id": key, "item_name": row["item_name"], "supplier_prices": []}
        grouped[key]["supplier_prices"].append(
            {"supplier_id": row["supplier_id"], "supplier_name": row["supplier_name"], "unit_cost": float(row["agreed_unit_cost"]), "currency": row["currency"]}
        )
    for value in grouped.values():
        prices = [entry["unit_cost"] for entry in value["supplier_prices"]]
        value["lowest_cost"] = min(prices) if prices else None
        value["highest_cost"] = max(prices) if prices else None
        value["spread"] = max(prices) - min(prices) if prices else 0
    return list(grouped.values())


async def get_price_movements(session: AsyncSession, threshold_percent: float = 5.0) -> dict[str, Any]:
    result = await session.execute(
        text(
            "WITH ordered AS ("
            " SELECT c.*, LAG(unit_cost) OVER (PARTITION BY item_id ORDER BY effective_at) AS previous_cost"
            " FROM item_costs c"
            ")"
            " SELECT c.item_id, i.name AS item_name, c.previous_cost, c.unit_cost, c.effective_at "
            "FROM ordered c JOIN items i ON i.id = c.item_id "
            "WHERE c.previous_cost IS NOT NULL AND c.previous_cost > 0 ORDER BY c.effective_at DESC"
        )
    )
    movements = []
    for row in _rows(result):
        previous = Decimal(str(row["previous_cost"]))
        current = Decimal(str(row["unit_cost"]))
        change_percent = float((current - previous) / previous * 100) if previous else 0
        movements.append({**row, "change_percent": change_percent})
    return {
        "threshold_percent": threshold_percent,
        "alerts": [row for row in movements if row["change_percent"] >= threshold_percent],
        "movements": movements,
    }


async def get_stock_valuation(session: AsyncSession, restaurant_id: int) -> dict[str, Any]:
    result = await session.execute(
        text(
            "SELECT i.id AS item_id, i.name, i.base_unit, st.quantity, st.par_quantity, "
            "COALESCE(c.unit_cost, 0) AS unit_cost, c.currency, st.quantity * COALESCE(c.unit_cost, 0) AS value "
            "FROM item_stock st JOIN items i ON i.id = st.item_id "
            "LEFT JOIN LATERAL ("
            " SELECT unit_cost, currency FROM item_costs c WHERE c.item_id = st.item_id "
            " ORDER BY effective_at DESC LIMIT 1"
            ") c ON true WHERE st.restaurant_id = :restaurant_id ORDER BY i.name"
        ),
        {"restaurant_id": restaurant_id},
    )
    rows = _rows(result)
    return {"restaurant_id": restaurant_id, "items": rows, "total_value": sum(float(row["value"] or 0) for row in rows)}


async def get_stock_variance(session: AsyncSession, restaurant_id: int, days: int = 30) -> list[dict[str, Any]]:
    result = await session.execute(
        text(
            "SELECT icl.id, icl.inventory_count_id, ic.counted_at, i.name AS item_name, i.base_unit, "
            "icl.system_quantity, icl.counted_quantity, "
            # The live table has no stored variance column; the canonical SQL
            # schema defines it as a generated counted minus system column.
            "(icl.counted_quantity - icl.system_quantity) AS variance "
            "FROM inventory_count_lines icl "
            "JOIN inventory_counts ic ON ic.id = icl.inventory_count_id "
            "JOIN items i ON i.id = icl.item_id "
            "WHERE ic.restaurant_id = :restaurant_id AND ic.counted_at >= CURRENT_TIMESTAMP - CAST(:days AS INTEGER) * INTERVAL '1 day' "
            "ORDER BY ic.counted_at DESC"
        ),
        {"restaurant_id": restaurant_id, "days": days},
    )
    return _rows(result)


async def get_actual_vs_theoretical_usage(session: AsyncSession, restaurant_id: int, start: date, end: date) -> dict[str, Any]:
    params = {"restaurant_id": restaurant_id, "start": start, "end": end + timedelta(days=1)}
    theoretical_rows = _rows(
        await session.execute(
            text(
                "SELECT ri.item_id, i.name, i.base_unit, SUM(ri.quantity * cri.quantity) AS theoretical_quantity "
                "FROM customer_receipt_items cri "
                "JOIN customer_receipts cr ON cr.id = cri.customer_receipt_id "
                "JOIN recipe_items ri ON ri.recipe_id = cri.recipe_id "
                "JOIN items i ON i.id = ri.item_id "
                "WHERE cr.restaurant_id = :restaurant_id AND cr.business_date BETWEEN :start AND :end "
                "GROUP BY ri.item_id, i.name, i.base_unit"
            ),
            params,
        )
    )
    actual_rows = _rows(
        await session.execute(
            text(
                "SELECT item_id, i.name, i.base_unit, SUM(-quantity_delta) AS actual_quantity "
                "FROM item_transactions t JOIN items i ON i.id = t.item_id "
                "WHERE restaurant_id = :restaurant_id AND transaction_type = 'sale_usage' "
                "AND occurred_at >= :start AND occurred_at < :end "
                "GROUP BY t.item_id, i.name, i.base_unit"
            ),
            params,
        )
    )
    theoretical = {int(row["item_id"]): row for row in theoretical_rows}
    actual = {int(row["item_id"]): row for row in actual_rows}
    item_ids = sorted(set(theoretical) | set(actual))
    usage = []
    for item_id in item_ids:
        theo = Decimal(str(theoretical.get(item_id, {}).get("theoretical_quantity", 0)))
        act = Decimal(str(actual.get(item_id, {}).get("actual_quantity", 0)))
        usage.append(
            {
                "item_id": item_id,
                "item_name": theoretical.get(item_id, actual.get(item_id, {})).get("name"),
                "base_unit": theoretical.get(item_id, actual.get(item_id, {})).get("base_unit"),
                "theoretical_quantity": float(theo),
                "actual_quantity": float(act),
                "variance": float(act - theo),
                "variance_percent": float((act - theo) / theo * 100) if theo else None,
            }
        )
    return {"restaurant_id": restaurant_id, "start_date": start, "end_date": end, "usage": usage}


async def _food_costs(session: AsyncSession, restaurant_id: int, start: date, end: date) -> dict[str, Any]:
    params = {"restaurant_id": restaurant_id, "start": start, "end": end + timedelta(days=1)}
    theoretical_result = _row(
        await session.execute(
            text(
                "WITH usage AS ("
                " SELECT ri.item_id, SUM(ri.quantity * cri.quantity) AS quantity"
                " FROM customer_receipt_items cri"
                " JOIN customer_receipts cr ON cr.id = cri.customer_receipt_id"
                " JOIN recipe_items ri ON ri.recipe_id = cri.recipe_id"
                " WHERE cr.restaurant_id = :restaurant_id AND cr.business_date BETWEEN :start AND :end"
                " GROUP BY ri.item_id"
                ") SELECT COALESCE(SUM(usage.quantity * c.unit_cost), 0) AS cost FROM usage "
                "LEFT JOIN LATERAL (SELECT unit_cost FROM item_costs ic WHERE ic.item_id = usage.item_id ORDER BY effective_at DESC LIMIT 1) c ON true"
            ),
            params,
        )
    )
    actual_result = _row(
        await session.execute(
            text(
                "WITH usage AS ("
                " SELECT item_id, SUM(-quantity_delta) AS quantity FROM item_transactions"
                " WHERE restaurant_id = :restaurant_id AND transaction_type = 'sale_usage'"
                " AND occurred_at >= :start AND occurred_at < :end GROUP BY item_id"
                ") SELECT COALESCE(SUM(usage.quantity * c.unit_cost), 0) AS cost FROM usage "
                "LEFT JOIN LATERAL (SELECT unit_cost FROM item_costs ic WHERE ic.item_id = usage.item_id ORDER BY effective_at DESC LIMIT 1) c ON true"
            ),
            params,
        )
    )
    sales_result = _row(
        await session.execute(
            text("SELECT COALESCE(SUM(net_price), 0) AS sales FROM customer_receipt_items cri JOIN customer_receipts cr ON cr.id = cri.customer_receipt_id WHERE cr.restaurant_id = :restaurant_id AND business_date BETWEEN :start AND :end"),
            params,
        )
    )
    return {
        "actual_food_cost": float(actual_result["cost"] or 0),
        "theoretical_food_cost": float(theoretical_result["cost"] or 0),
        "sales": float(sales_result["sales"] or 0),
    }


async def get_food_cost_summary(session: AsyncSession, restaurant_id: int, start: date, end: date, labor_cost: float = 0) -> dict[str, Any]:
    costs = await _food_costs(session, restaurant_id, start, end)
    variance = costs["actual_food_cost"] - costs["theoretical_food_cost"]
    food_cost_percent = costs["actual_food_cost"] / costs["sales"] * 100 if costs["sales"] else None
    theoretical_percent = costs["theoretical_food_cost"] / costs["sales"] * 100 if costs["sales"] else None
    prime = costs["actual_food_cost"] + labor_cost
    prime_percent = prime / costs["sales"] * 100 if costs["sales"] else None
    return {
        **costs,
        "variance": variance,
        "actual_food_cost_percent": food_cost_percent,
        "theoretical_food_cost_percent": theoretical_percent,
        "supplied_labor_cost": labor_cost,
        "prime_cost": prime,
        "prime_cost_percent": prime_percent,
        "labor_data_available": False,
        "start_date": start,
        "end_date": end,
    }


async def get_dish_performance(session: AsyncSession, restaurant_id: int, start: date, end: date) -> list[dict[str, Any]]:
    recipe_costs = {row["recipe_id"]: row for row in await get_recipe_costs(session, restaurant_id)}
    result = await session.execute(
        text(
            "SELECT r.id AS recipe_id, r.name, r.price, SUM(cri.quantity) AS quantity_sold, "
            "SUM(cri.net_price) AS revenue, SUM(cri.gross_price - cri.discount) AS net_revenue "
            "FROM recipes r LEFT JOIN customer_receipt_items cri ON cri.recipe_id = r.id "
            "LEFT JOIN customer_receipts cr ON cr.id = cri.customer_receipt_id "
            "AND cr.restaurant_id = :restaurant_id AND cr.business_date BETWEEN :start AND :end "
            "WHERE r.restaurant_id = :restaurant_id GROUP BY r.id, r.name, r.price ORDER BY r.name"
        ),
        {"restaurant_id": restaurant_id, "start": start, "end": end},
    )
    rows = _rows(result)
    active = [row for row in rows if float(row["quantity_sold"] or 0) > 0]
    total_sold = sum(float(row["quantity_sold"] or 0) for row in active)
    total_revenue = sum(float(row["revenue"] or 0) for row in active)
    performance = []
    for row in rows:
        cost = recipe_costs.get(int(row["recipe_id"]), {})
        quantity = float(row["quantity_sold"] or 0)
        revenue = float(row["revenue"] or 0)
        price = float(row["price"] or 0)
        cost_per_serving = float(cost.get("cost_per_portion", 0))
        margin = price - cost_per_serving
        performance.append(
            {
                "recipe_id": row["recipe_id"],
                "name": row["name"],
                "quantity_sold": quantity,
                "revenue": revenue,
                "price": price,
                "cost_per_serving": cost_per_serving,
                "contribution_margin": margin,
                "food_cost_percent": (cost_per_serving / price * 100) if price else None,
                "contribution": quantity * margin,
                "popularity_share": quantity / total_sold if total_sold else 0,
                "revenue_share": revenue / total_revenue if total_revenue else 0,
            }
        )
    sold_performance = [row for row in performance if row["quantity_sold"] > 0]
    avg_margin = (
        sum(row["contribution_margin"] for row in sold_performance) / len(sold_performance)
        if sold_performance else 0
    )
    avg_popularity = total_sold / len(sold_performance) if sold_performance else 0
    for row in performance:
        high_popularity = row["quantity_sold"] >= avg_popularity
        high_margin = row["contribution_margin"] >= avg_margin
        row["classification"] = (
            "Star" if high_popularity and high_margin
            else "Plow Horse" if high_popularity
            else "Puzzle" if high_margin
            else "Dog"
        )
    return performance


async def get_sales_mix(session: AsyncSession, restaurant_id: int, start: date, end: date) -> dict[str, Any]:
    performance = await get_dish_performance(session, restaurant_id, start, end)
    total_quantity = sum(row["quantity_sold"] for row in performance)
    total_revenue = sum(row["revenue"] for row in performance)
    return {"start_date": start, "end_date": end, "items": performance, "total_quantity_sold": total_quantity, "total_revenue": total_revenue}


async def get_menu_insights(session: AsyncSession, restaurant_id: int, start: date, end: date) -> dict[str, Any]:
    performance = await get_dish_performance(session, restaurant_id, start, end)
    matrix = defaultdict(list)
    for row in performance:
        matrix[row["classification"]].append(row)
    return {
        "best_selling": sorted(performance, key=lambda row: row["quantity_sold"], reverse=True)[:10],
        "high_margin": sorted(performance, key=lambda row: row["contribution_margin"], reverse=True)[:10],
        "popular_low_margin": sorted((row for row in performance if row["classification"] == "Plow Horse"), key=lambda row: row["quantity_sold"], reverse=True),
        "low_selling": sorted((row for row in performance if row["quantity_sold"] < 1), key=lambda row: row["quantity_sold"]),
        "menu_engineering_matrix": {classification: rows for classification, rows in matrix.items()},
    }


async def get_price_impact(session: AsyncSession, request: PriceImpactRequest) -> dict[str, Any]:
    current = await get_current_ingredient_costs(session)
    current_cost = next((float(row["unit_cost"] or 0) for row in current if int(row["id"]) == request.item_id), 0)
    new_cost = current_cost * (1 + request.price_change_percent / 100)
    affected = _rows(
        await session.execute(
            text(
                "SELECT r.id AS recipe_id, r.name, r.price, ri.quantity FROM recipe_items ri "
                "JOIN recipes r ON r.id = ri.recipe_id WHERE ri.item_id = :item_id"
            ),
            {"item_id": request.item_id},
        )
    )
    results = []
    for row in affected:
        change = Decimal(str(row["quantity"])) * (Decimal(str(new_cost)) - Decimal(str(current_cost)))
        results.append(
            {
                "recipe_id": row["recipe_id"],
                "name": row["name"],
                "price": float(row["price"]),
                "cost_change_per_serving": float(change),
                "new_margin": float(Decimal(str(row["price"])) - change),
            }
        )
    return {"item_id": request.item_id, "current_unit_cost": current_cost, "new_unit_cost": new_cost, "recipes": results}


async def get_recipe_pricing(
    session: AsyncSession,
    recipe_id: int,
    restaurant_id: int,
    target_food_cost_percent: float = 30.0,
    suggested_price: float | None = None,
) -> dict[str, Any]:
    details = await get_recipe_cost_details(session, recipe_id, restaurant_id)
    if not details:
        return {}
    cost = float(details["cost_per_portion"])
    recommended = suggested_price or (cost / (target_food_cost_percent / 100) if target_food_cost_percent else cost)
    return {
        "recipe_id": recipe_id,
        "cost_per_portion": cost,
        "current_price": details["price"],
        "target_food_cost_percent": target_food_cost_percent,
        "recommended_price": recommended,
        "suggested_price": suggested_price,
        "recommendation": "Keep current price" if details["price"] >= recommended else "Consider increasing price",
    }


async def get_ingredient_matches(session: AsyncSession, query: str) -> list[dict[str, Any]]:
    ingredients = await get_ingredients(session, query=query)
    suppliers = _rows(
        await session.execute(
            text(
                "SELECT i.id AS item_id, i.name AS item_name, s.name AS supplier_name, sci.agreed_unit_cost "
                "FROM items i LEFT JOIN supplier_contract_items sci ON sci.item_id = i.id "
                "LEFT JOIN supplier_contracts sc ON sc.id = sci.supplier_contract_id "
                "LEFT JOIN suppliers s ON s.id = sc.supplier_id WHERE LOWER(i.name) LIKE :query ORDER BY i.name"
            ),
            {"query": f"%{query.lower()}%"},
        )
    )
    by_item: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in suppliers:
        by_item[int(row["item_id"])].append(row)
    matches = []
    for ingredient in ingredients:
        candidates = by_item.get(int(ingredient["id"]), [])
        tokens = set(ingredient["name"].lower().split())
        scored = []
        for candidate in candidates:
            supplier_name = candidate.get("supplier_name") or ""
            overlap = len(tokens & set(supplier_name.lower().split()))
            scored.append({**candidate, "confidence": min(0.95, 0.5 + overlap * 0.15)})
        matches.append({"ingredient": ingredient, "supplier_matches": sorted(scored, key=lambda row: row["confidence"], reverse=True)})
    return matches


async def get_recipe_media(
    session: AsyncSession, recipe_id: int, restaurant_id: int
) -> dict[str, Any]:
    exists = await session.scalar(
        text(
            "SELECT true FROM recipes WHERE id = :id "
            "AND restaurant_id = :restaurant_id"
        ),
        {"id": recipe_id, "restaurant_id": restaurant_id},
    )
    return {"recipe_id": recipe_id, "photo_url": None, "instructional_video_url": None, "available": bool(exists), "storage_supported": False}


async def get_recipe_card(
    session: AsyncSession, recipe_id: int, restaurant_id: int
) -> dict[str, Any]:
    details = await get_recipe_cost_details(session, recipe_id, restaurant_id)
    if not details:
        return {}
    return {
        "recipe_id": recipe_id,
        "name": details["recipe"]["name"],
        "category": details["recipe"]["category"],
        "ingredients": details["ingredients"],
        "portions": details["portions"],
        "prep_steps": [],
        "media": await get_recipe_media(session, recipe_id, restaurant_id),
    }


async def get_recipe_labels(
    session: AsyncSession, recipe_id: int, label_type: str, restaurant_id: int
) -> dict[str, Any]:
    details = await get_recipe_cost_details(session, recipe_id, restaurant_id)
    if not details:
        return {}
    return {
        "recipe_id": recipe_id,
        "label_type": label_type,
        "name": details["recipe"]["name"],
        "ingredients": [row["ingredient_name"] for row in details["ingredients"]],
        "declaration_supported": False,
    }


async def get_recipe_allergens(
    session: AsyncSession, recipe_id: int, restaurant_id: int
) -> dict[str, Any]:
    details = await get_recipe_cost_details(session, recipe_id, restaurant_id)
    if not details:
        return {}
    return {"recipe_id": recipe_id, "allergens": [], "ingredient_allergens": [], "persistence_supported": False}


async def get_conversions(session: AsyncSession) -> dict[str, Any]:
    result = await session.execute(text("SELECT id, name, base_unit FROM items ORDER BY name"))
    return {
        "items": [dict(row) for row in result.mappings()],
        "conversion_factors": [],
        "schema_support": "Base units only; conversion-factor persistence is not in the product schema.",
    }


async def ai_cost_recipe(
    session: AsyncSession, request: RecipeCostingRequest, restaurant_id: int
) -> dict[str, Any]:
    details = await get_recipe_cost_details(session, request.recipe_id, restaurant_id)
    if not details:
        return {}
    pricing = await get_recipe_pricing(
        session,
        request.recipe_id,
        restaurant_id,
        float(request.target_food_cost_percent),
        float(request.suggested_price or 0) or None,
    )
    recommendations = []
    if float(details["price"]) < pricing["recommended_price"]:
        recommendations.append("Increase menu price to meet the target food-cost percentage.")
    if details["food_cost_percent"] and details["food_cost_percent"] > request.target_food_cost_percent:
        recommendations.append("Review ingredient portions or supplier prices.")
    return {"pricing": pricing, "recommendations": recommendations}


async def record_purchase_line(
    session: AsyncSession, payload: PurchaseLineCreate, restaurant_id: int
) -> dict[str, Any]:
    invoice = _row(
        await session.execute(
            text(
                "SELECT id, restaurant_id, supplier_id, currency FROM invoices "
                "WHERE id = :id AND restaurant_id = :restaurant_id"
            ),
            {"id": payload.invoice_id, "restaurant_id": restaurant_id},
        )
    )
    if not invoice:
        return {}
    line_total = payload.quantity * payload.unit_cost
    result = await session.execute(
        text(
            "INSERT INTO invoice_items (invoice_id, item_id, quantity, unit_cost, line_total, currency) "
            "VALUES (:invoice_id, :item_id, :quantity, :unit_cost, :line_total, :currency) "
            "RETURNING id"
        ),
        {"invoice_id": payload.invoice_id, "item_id": payload.item_id, "quantity": payload.quantity, "unit_cost": payload.unit_cost, "line_total": line_total, "currency": payload.currency},
    )
    invoice_item_id = result.scalar_one()
    cost_result = await session.execute(
        text(
            "INSERT INTO item_costs (restaurant_id, item_id, supplier_id, invoice_item_id, unit_cost, currency, effective_at) "
            "VALUES (:restaurant_id, :item_id, :supplier_id, :invoice_item_id, :unit_cost, :currency, CURRENT_TIMESTAMP) RETURNING id"
        ),
        {**invoice, "item_id": payload.item_id, "invoice_item_id": invoice_item_id, "unit_cost": payload.unit_cost, "currency": payload.currency},
    )
    await session.execute(
        text(
            "INSERT INTO item_transactions (restaurant_id, item_id, transaction_type, quantity_delta, reason, invoice_item_id) "
            "VALUES (:restaurant_id, :item_id, 'purchase', :quantity, 'Invoice receiving', :invoice_item_id)"
        ),
        {"restaurant_id": invoice["restaurant_id"], "item_id": payload.item_id, "quantity": payload.quantity, "invoice_item_id": invoice_item_id},
    )
    await session.commit()
    return {
        "invoice_item_id": invoice_item_id,
        "item_cost_id": cost_result.scalar_one(),
        "quantity": float(payload.quantity),
        "unit": "invoice_unit",
        "unit_cost": float(payload.unit_cost),
        "line_total": float(line_total),
        "allocated_tax": float(payload.allocated_tax),
        "allocated_charges": float(payload.allocated_charges),
        "currency": payload.currency,
        "product_price_updated": True,
    }
