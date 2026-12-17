from datetime import date, timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_request_context
from app.core.context import RequestContext
from app.core.db import get_session
from app.services.assistant.ai_tool import ai_tool
from app.services.menu import service
from app.services.menu.schemas import (
    IngredientCreate,
    PriceImpactRequest,
    PurchaseLineCreate,
    RecipeCostingRequest,
    RecipeCreate,
    RecipeIngredientCreate,
)

router = APIRouter(tags=["menu"])


def _date_range(start: date | None, end: date | None) -> tuple[date, date]:
    end = end or date.today()
    return start or end - timedelta(days=30), end


def _require(value: Any, not_found: str = "Record not found") -> Any:
    if value is None or value == []:
        raise HTTPException(status_code=404, detail=not_found)
    return value


@router.get("/status")
@ai_tool(description="Check menu service status and implemented Kitchen Ops functions", name="get_menu_status")
async def get_menu_status():
    return {
        "service": "menu",
        "status": "implemented",
        "menu.items.functions": service.MENU_ITEMS_FUNCTIONS,
        "menu.cost.functions": service.MENU_COST_FUNCTIONS,
    }


@router.get("/recipes")
@ai_tool(description="Read the recipe, prep-method, and sub-recipe library", name="get_recipe_library")
async def get_recipe_library(
    context: RequestContext = Depends(get_request_context), recipe_type: str | None = None, active_only: bool = False,
    session: AsyncSession = Depends(get_session),
):
    return await service.get_recipes(session, restaurant_id=context.restaurant_id, recipe_type=recipe_type, active_only=active_only)


@router.get("/recipes/{recipe_id}")
@ai_tool(description="Read a recipe with ingredients and calculated serving cost", name="get_recipe_details")
async def get_recipe_details(
    recipe_id: int,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return _require(
        await service.get_recipe_cost_details(
            session, recipe_id, context.restaurant_id
        ),
        "Recipe not found",
    )


@router.get("/recipes/{recipe_id}/media")
@ai_tool(description="Read recipe photo and instructional video links", name="get_recipe_media")
async def get_recipe_media(
    recipe_id: int,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return _require(
        await service.get_recipe_media(session, recipe_id, context.restaurant_id),
        "Recipe not found",
    )


@router.get("/ingredient-matching")
@ai_tool(description="Match supplier product names to internal ingredients with confidence scores", name="get_ingredient_matching")
async def get_ingredient_matching(query: str, session: AsyncSession = Depends(get_session)):
    return await service.get_ingredient_matches(session, query)


@router.get("/ingredient-units")
@ai_tool(description="Read ingredient base units and available conversion factors", name="get_ingredient_units")
async def get_ingredient_units(session: AsyncSession = Depends(get_session)):
    return await service.get_conversions(session)


@router.get("/ingredients")
@ai_tool(description="Read the ingredient master database", name="get_ingredients")
async def get_ingredients(query: str | None = None, active_only: bool = False, session: AsyncSession = Depends(get_session)):
    return await service.get_ingredients(session, query=query, active_only=active_only)


@router.post("/ingredients", status_code=201)
@ai_tool(description="Create an ingredient in the master database", name="create_ingredient")
async def create_ingredient(payload: IngredientCreate, session: AsyncSession = Depends(get_session)):
    return await service.create_ingredient(session, payload)


@router.get("/recipe-types")
@ai_tool(description="Classify recipes as prep recipes or finished-dish recipes", name="get_recipe_types")
async def get_recipe_types(context: RequestContext = Depends(get_request_context), session: AsyncSession = Depends(get_session)):
    return await service.get_recipes(session, restaurant_id=context.restaurant_id, active_only=False)


@router.get("/recipes/{recipe_id}/ingredients")
@ai_tool(description="Read ingredient quantities, units, and yield conversion state", name="get_recipe_ingredients")
async def get_recipe_ingredients(
    recipe_id: int,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return await service.get_recipe_ingredients(
        session, recipe_id, context.restaurant_id
    )


@router.post("/recipes", status_code=201)
@ai_tool(description="Create a prep or finished-dish recipe", name="create_recipe")
async def create_recipe(
    payload: RecipeCreate,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return await service.create_recipe(session, payload, restaurant_id=context.restaurant_id)


@router.post("/recipes/{recipe_id}/ingredients", status_code=201)
@ai_tool(description="Add or replace an ingredient quantity in a recipe", name="add_recipe_ingredient")
async def add_recipe_ingredient(
    recipe_id: int,
    payload: RecipeIngredientCreate,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return await service.add_recipe_ingredient(
        session, recipe_id, payload, restaurant_id=context.restaurant_id
    )


@router.get("/recipes/{recipe_id}/portion-cost")
@ai_tool(description="Calculate portion-level recipe cost", name="get_portion_cost")
async def get_portion_cost(
    recipe_id: int,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return _require(
        await service.get_recipe_cost_details(
            session, recipe_id, context.restaurant_id
        ),
        "Recipe not found",
    )


@router.get("/recipe-costs")
@ai_tool(description="Calculate cost per recipe and per serving", name="get_recipe_costs")
async def get_recipe_costs(context: RequestContext = Depends(get_request_context), session: AsyncSession = Depends(get_session)):
    return await service.get_recipe_costs(session, context.restaurant_id)


@router.get("/ingredient-costs/current")
@ai_tool(description="Read the latest automatically updated ingredient costs", name="get_current_ingredient_costs")
async def get_current_ingredient_costs(session: AsyncSession = Depends(get_session)):
    return await service.get_current_ingredient_costs(session)


@router.get("/recipes/{recipe_id}/card")
@ai_tool(description="Read a kitchen-tablet recipe card", name="get_recipe_card")
async def get_recipe_card(
    recipe_id: int,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return _require(
        await service.get_recipe_card(session, recipe_id, context.restaurant_id),
        "Recipe not found",
    )


@router.get("/recipes/{recipe_id}/allergens")
@ai_tool(description="Read recipe allergen tracking state", name="get_recipe_allergens")
async def get_recipe_allergens(
    recipe_id: int,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return _require(
        await service.get_recipe_allergens(session, recipe_id, context.restaurant_id),
        "Recipe not found",
    )


@router.get("/recipes/{recipe_id}/labels")
@ai_tool(description="Generate prep or product labels for a recipe", name="get_recipe_labels")
async def get_recipe_labels(
    recipe_id: int,
    context: RequestContext = Depends(get_request_context),
    label_type: str = "prep",
    session: AsyncSession = Depends(get_session),
):
    return _require(
        await service.get_recipe_labels(
            session, recipe_id, label_type, context.restaurant_id
        ),
        "Recipe not found",
    )


@router.post("/ai/costing")
@ai_tool(description="Generate AI-assisted ingredient matching and recipe costing recommendations", name="ai_cost_recipe")
async def ai_cost_recipe(
    payload: RecipeCostingRequest,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return _require(
        await service.ai_cost_recipe(session, payload, context.restaurant_id),
        "Recipe not found",
    )


@router.get("/cost/stock-variance")
@ai_tool(description="Identify stock variance from inventory count lines", name="get_stock_variance")
async def get_stock_variance(context: RequestContext = Depends(get_request_context), days: int = 30, session: AsyncSession = Depends(get_session)):
    return await service.get_stock_variance(session, context.restaurant_id, days)


@router.get("/cost/usage-variance")
@ai_tool(description="Compare actual and theoretical ingredient usage", name="get_usage_variance")
async def get_usage_variance(
    context: RequestContext = Depends(get_request_context), start: date | None = None, end: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    start, end = _date_range(start, end)
    return await service.get_actual_vs_theoretical_usage(session, context.restaurant_id, start, end)


@router.post("/cost/purchase-lines", status_code=201)
@ai_tool(description="Record invoice quantities, prices, taxes, charges, and receiving stock", name="record_purchase_line")
async def record_purchase_line(
    payload: PurchaseLineCreate,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return _require(
        await service.record_purchase_line(
            session, payload, context.restaurant_id
        ),
        "Invoice not found",
    )


@router.get("/cost/supplier-prices")
@ai_tool(description="Compare item prices across suppliers", name="get_supplier_prices")
async def get_supplier_prices(item_id: int | None = None, session: AsyncSession = Depends(get_session)):
    return await service.get_supplier_price_comparison(session, item_id)


@router.get("/cost/price-alerts")
@ai_tool(description="Identify unexpected ingredient price increases", name="get_price_alerts")
async def get_price_alerts(threshold_percent: float = 5, session: AsyncSession = Depends(get_session)):
    return (await service.get_price_movements(session, threshold_percent))["alerts"]


@router.get("/cost/purchase-price-history")
@ai_tool(description="Read product-level purchase price history", name="get_purchase_price_history")
async def get_purchase_price_history(item_id: int | None = None, session: AsyncSession = Depends(get_session)):
    return await service.get_ingredient_cost_history(session, item_id)


@router.get("/cost/stock-valuation")
@ai_tool(description="Read stock quantities and current-cost valuation", name="get_menu_stock_valuation")
async def get_menu_stock_valuation(context: RequestContext = Depends(get_request_context), session: AsyncSession = Depends(get_session)):
    return await service.get_stock_valuation(session, context.restaurant_id)


@router.get("/cost/product-price-updates")
@ai_tool(description="Read product prices updated from invoice receiving data", name="get_product_price_updates")
async def get_product_price_updates(session: AsyncSession = Depends(get_session)):
    history = await service.get_ingredient_cost_history(session)
    return [row for row in history if row["invoice_item_id"] is not None]


@router.get("/cost/profitability")
@ai_tool(description="Analyze dish-level contribution and profitability", name="get_profitability")
async def get_profitability(
    context: RequestContext = Depends(get_request_context), start: date | None = None, end: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    start, end = _date_range(start, end)
    return await service.get_dish_performance(session, context.restaurant_id, start, end)


@router.get("/cost/food-cost")
@ai_tool(description="Compare actual and theoretical food cost", name="get_food_cost")
async def get_food_cost(
    context: RequestContext = Depends(get_request_context), start: date | None = None, end: date | None = None, labor_cost: float = 0,
    session: AsyncSession = Depends(get_session),
):
    start, end = _date_range(start, end)
    return await service.get_food_cost_summary(session, context.restaurant_id, start, end, labor_cost)


@router.get("/cost/food-cost-percent")
@ai_tool(description="Calculate food cost as a percentage of sales", name="get_food_cost_percent")
async def get_food_cost_percent(
    context: RequestContext = Depends(get_request_context), start: date | None = None, end: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    start, end = _date_range(start, end)
    return await service.get_food_cost_summary(session, context.restaurant_id, start, end)


@router.get("/cost/prime-cost")
@ai_tool(description="Calculate prime cost using supplied labor cost and tracked food cost", name="get_prime_cost")
async def get_prime_cost(
    context: RequestContext = Depends(get_request_context), start: date | None = None, end: date | None = None, labor_cost: float = 0,
    session: AsyncSession = Depends(get_session),
):
    start, end = _date_range(start, end)
    return await service.get_food_cost_summary(session, context.restaurant_id, start, end, labor_cost)


@router.get("/cost/price-movements")
@ai_tool(description="Report ingredient price movement history", name="get_price_movements")
async def get_price_movements(threshold_percent: float = 5, session: AsyncSession = Depends(get_session)):
    return await service.get_price_movements(session, threshold_percent)


@router.get("/cost/sales-mix")
@ai_tool(description="Analyze sales mix and dish popularity", name="get_sales_mix")
async def get_sales_mix(
    context: RequestContext = Depends(get_request_context), start: date | None = None, end: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    start, end = _date_range(start, end)
    return await service.get_sales_mix(session, context.restaurant_id, start, end)


@router.get("/cost/menu-insights")
@ai_tool(description="Identify best-selling, high-margin, popular low-margin, and low-selling dishes", name="get_menu_insights")
async def get_menu_insights(
    context: RequestContext = Depends(get_request_context), start: date | None = None, end: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    start, end = _date_range(start, end)
    return await service.get_menu_insights(session, context.restaurant_id, start, end)


@router.get("/cost/menu-engineering")
@ai_tool(description="Classify dishes as Stars, Plow Horses, Puzzles, or Dogs", name="get_menu_engineering")
async def get_menu_engineering(
    context: RequestContext = Depends(get_request_context), start: date | None = None, end: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    start, end = _date_range(start, end)
    return (await service.get_menu_insights(session, context.restaurant_id, start, end))["menu_engineering_matrix"]


@router.post("/cost/price-impact")
@ai_tool(description="Assess ingredient price-change impact on menu margins", name="get_price_impact")
async def get_price_impact(payload: PriceImpactRequest, session: AsyncSession = Depends(get_session)):
    return await service.get_price_impact(session, payload)


@router.get("/cost/pricing-decisions")
@ai_tool(description="Recommend menu prices from target food-cost percentages", name="get_pricing_decision")
async def get_pricing_decision(
    recipe_id: int,
    context: RequestContext = Depends(get_request_context),
    target_food_cost_percent: float = 30,
    session: AsyncSession = Depends(get_session),
):
    return _require(
        await service.get_recipe_pricing(
            session,
            recipe_id,
            context.restaurant_id,
            target_food_cost_percent,
        ),
        "Recipe not found",
    )


