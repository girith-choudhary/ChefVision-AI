from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_request_context
from app.core.context import RequestContext
from app.core.db import get_session
from app.services.assistant.ai_tool import ai_tool
from app.services.forecasting import service
from app.services.forecasting.service import PosReceiptImport

router = APIRouter(
    tags=["forecasting"],
    dependencies=[Depends(get_request_context)],
)


class QuestionPayload(BaseModel):
    question: str = Field(min_length=1)


async def _run_report(report_func, *args):
    try:
        return await report_func(*args)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/status")
@ai_tool(description="Check the forecasting service status", name="get_forecasting_status")
async def get_forecasting_status():
    return {"service": "forecasting", "status": "active"}


@router.get("/recurring-non-compliance")
@ai_tool(description="Identify recurring non-compliance and stock-control reasons", name="recurring_non_compliance")
async def recurring_non_compliance(session: AsyncSession = Depends(get_session)):
    return await service.recurring_non_compliance(session)


@router.get("/stock-variance")
@ai_tool(description="Identify counted stock variances", name="stock_variance")
async def stock_variance(session: AsyncSession = Depends(get_session)):
    return await service.stock_variance(session)


@router.get("/theoretical-vs-actual-usage")
@ai_tool(description="Compare theoretical and actual ingredient usage", name="theoretical_vs_actual_usage")
async def theoretical_vs_actual_usage(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.actual_vs_theoretical_usage(session, start_date, end_date)


@router.get("/waste-leakage")
@ai_tool(description="Detect waste and stock leakage", name="waste_leakage")
async def waste_leakage(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.waste_and_leakage(session, start_date, end_date)


@router.get("/operational-health")
@ai_tool(description="Diagnostic operational health score per location. Use only when the user asks whether the system is down or unhealthy; never to answer business questions.", name="operational_health")
async def operational_health(session: AsyncSession = Depends(get_session)):
    return await service.operational_health_scores(session)


@router.get("/outlet-rankings")
@ai_tool(description="Rank the active outlet using its operational health score", name="outlet_rankings")
async def outlet_rankings(session: AsyncSession = Depends(get_session)):
    return await service.outlet_rankings(session)


@router.get("/regional-company-report")
@ai_tool(description="Report performance for the active restaurant", name="regional_company_report")
async def regional_company_report(session: AsyncSession = Depends(get_session)):
    return await service.regional_and_company_report(session)


@router.get("/cross-location-problems")
@ai_tool(description="Identify recurring problems for the active restaurant", name="cross_location_problems")
async def cross_location_problems(session: AsyncSession = Depends(get_session)):
    return await service.cross_location_problems(session)


@router.get("/corrective-actions")
@ai_tool(description="Confirm whether corrective actions are closed", name="corrective_actions")
async def corrective_actions(session: AsyncSession = Depends(get_session)):
    return await service.corrective_actions(session)


@router.get("/weekly-management")
@ai_tool(description="Create weekly management and leadership reporting", name="weekly_management")
async def weekly_management(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.weekly_management_report(session, start_date, end_date)


@router.post("/ai/operational-performance")
@ai_tool(description="Answer AI questions about operational performance", name="ask_operational_performance")
async def ask_operational_performance(
    payload: QuestionPayload,
    session: AsyncSession = Depends(get_session),
):
    return await service.operational_performance_answer(session, payload.question)


@router.get("/pos-connections")
@ai_tool(description="Show read-only POS data connection status", name="pos_connections")
async def pos_connections(session: AsyncSession = Depends(get_session)):
    return await service.pos_data_connections(session)


@router.get("/unexpected-price-increases")
@ai_tool(description="Identify unexpected ingredient price increases", name="unexpected_price_increases")
async def unexpected_price_increases(session: AsyncSession = Depends(get_session)):
    return await service.unexpected_price_increases(session)


@router.get("/opening-closing-inventory")
@ai_tool(description="Calculate opening and closing inventory values", name="opening_closing_inventory")
async def opening_closing_inventory(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.opening_closing_inventory(session, start_date, end_date)


@router.get("/inventory-value-change")
@ai_tool(description="Calculate inventory value changes over a period", name="inventory_value_change")
async def inventory_value_change(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.inventory_value_change(session, start_date, end_date)


@router.get("/stock-flow")
@ai_tool(description="Track stock purchased, used, and remaining", name="stock_flow")
async def stock_flow(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.purchased_used_remaining(session, start_date, end_date)


@router.get("/discrepancies-waste")
@ai_tool(description="Identify discrepancies and potential waste", name="discrepancies_waste")
async def discrepancies_waste(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.discrepancies_and_waste(session, start_date, end_date)


@router.get("/controllable-pnl")
@ai_tool(description="Report daily controllable profit and loss", name="controllable_pnl")
async def controllable_pnl(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.daily_controllable_pnl(session, start_date, end_date)


@router.get("/daily-sales")
@ai_tool(description="Report daily sales", name="daily_sales")
async def daily_sales(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.daily_sales(session, start_date, end_date)


@router.get("/food-cost/actual")
@ai_tool(description="Calculate actual food cost", name="actual_food_cost")
async def actual_food_cost(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.food_cost(session, start_date, end_date, actual=True)


@router.get("/food-cost/theoretical")
@ai_tool(description="Calculate theoretical food cost", name="theoretical_food_cost")
async def theoretical_food_cost(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.food_cost(session, start_date, end_date, actual=False)


@router.get("/usage-variance")
@ai_tool(description="Compare actual and theoretical ingredient usage", name="usage_variance")
async def usage_variance(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.actual_vs_theoretical_usage(session, start_date, end_date)


@router.get("/food-usage")
@ai_tool(description="Report food usage by item and transaction class", name="food_usage")
async def food_usage(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.food_usage(session, start_date, end_date)


@router.get("/inventory-purchasing")
@ai_tool(description="Analyze inventory and purchasing performance", name="inventory_purchasing")
async def inventory_purchasing(session: AsyncSession = Depends(get_session)):
    return await service.inventory_purchasing_analysis(session)


@router.get("/price-movements")
@ai_tool(description="Report ingredient price movements", name="price_movements")
async def price_movements(session: AsyncSession = Depends(get_session)):
    return await service.price_movements(session)


@router.get("/price-alerts")
@ai_tool(description="Raise alerts for significant ingredient price increases", name="price_alerts")
async def price_alerts(session: AsyncSession = Depends(get_session)):
    return await service.price_movements(session, only_alerts=True)


@router.get("/category-budgets")
@ai_tool(description="List category budgets", name="category_budgets")
async def category_budgets():
    return service.unsupported_report("category budgets")


@router.get("/budget-vs-actual")
@ai_tool(description="Compare budgets with actual spending", name="budget_vs_actual")
async def budget_vs_actual():
    return service.unsupported_report("budget versus actual spending")


@router.get("/food-cost-percentage")
@ai_tool(description="Calculate food cost as a percentage of sales", name="food_cost_percentage")
async def food_cost_percentage(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.cost_percentages(session, start_date, end_date)


@router.get("/labor-costs")
@ai_tool(description="Summarize daily labor cost and hours", name="labor_costs")
async def labor_costs(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.daily_labor(session, start_date, end_date)


@router.get("/prime-cost")
@ai_tool(description="Track food plus labor prime cost", name="get_prime_cost_report")
async def get_prime_cost_report(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.cost_percentages(session, start_date, end_date)


@router.get("/sales-comparisons")
@ai_tool(description="Compare sales week over week and year over year", name="sales_comparisons")
async def sales_comparisons(session: AsyncSession = Depends(get_session)):
    return await service.sales_comparisons(session)


@router.get("/sales-mix")
@ai_tool(description="Analyze sales mix by dish", name="sales_mix")
async def sales_mix(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.sales_mix(session, start_date, end_date)


@router.get("/dish-profitability")
@ai_tool(description="Analyze dish contribution and profitability", name="dish_profitability")
async def dish_profitability(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.dish_profitability(session, start_date, end_date)


@router.get("/dishes/best-selling-high-margin")
@ai_tool(description="Identify best-selling and high-margin dishes", name="best_selling_dishes")
async def best_selling_dishes(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.dish_insights(session, start_date, end_date, "best_selling")


@router.get("/dishes/popular-low-margin")
@ai_tool(description="Identify popular dishes with low margins", name="popular_low_margin_dishes")
async def popular_low_margin_dishes(
    start_date: date | None = None,
    end_date: date | None = None,
    min_quantity: float = 10,
    max_margin_pct: float = 30,
    session: AsyncSession = Depends(get_session),
):
    return await service.dish_insights(
        session,
        start_date,
        end_date,
        "popular_low_margin",
        min_quantity,
        max_margin_pct,
    )


@router.get("/dishes/low-selling")
@ai_tool(description="Identify low-selling dishes", name="low_selling_dishes")
async def low_selling_dishes(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.dish_insights(session, start_date, end_date, "low_selling")


@router.get("/ingredient-price-impact")
@ai_tool(description="Assess ingredient price-change impact on menu margins", name="ingredient_price_impact")
async def ingredient_price_impact(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.ingredient_price_impact(session, start_date, end_date)


@router.get("/pricing-recommendations")
@ai_tool(description="Support menu pricing decisions", name="pricing_recommendations")
async def pricing_recommendations(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.menu_pricing_recommendations(session, start_date, end_date)


@router.post("/pos-sales/import")
@ai_tool(description="Import POS sales receipts", name="import_pos_sales_receipts")
async def import_pos_sales_receipts(
    receipts: list[PosReceiptImport],
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return await service.import_pos_receipts(session, receipts, context.restaurant_id)


@router.post("/pmix/import")
@ai_tool(description="Import PMIX sales data", name="import_pmix_receipts")
async def import_pmix_receipts(
    receipts: list[PosReceiptImport],
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
):
    return await service.import_pmix(session, receipts, context.restaurant_id)


@router.get("/daily-sales-entries")
@ai_tool(description="Report daily sales entries", name="daily_sales_entries")
async def daily_sales_entries(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.daily_sales(session, start_date, end_date)


@router.get("/consolidated")
@ai_tool(description="Consolidate reporting for the active restaurant", name="consolidated")
async def consolidated(
    start_date: date | None = None,
    end_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.consolidated_report(session, start_date, end_date)


@router.post("/ai/cost-financial-performance")
@ai_tool(description="Answer AI questions about costs and financial performance", name="ask_cost_financial_performance")
async def ask_cost_financial_performance(
    payload: QuestionPayload,
    session: AsyncSession = Depends(get_session),
):
    return await service.cost_performance_answer(session, payload.question)
