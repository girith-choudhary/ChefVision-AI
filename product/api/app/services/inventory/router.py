from collections.abc import Callable
from functools import wraps

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_request_context
from app.core.context import RequestContext
from app.core.db import get_session
from app.services.inventory import service
from app.services.assistant.ai_tool import ai_tool

from app.services.inventory.schemas import (
    ChecklistResultCreate,
    ChecklistRunCreate,
    ChecklistTemplateCreate,
    CorrectiveActionCreate,
    CorrectiveActionUpdate,
    EquipmentContractCreate,
    EquipmentCreate,
    EquipmentTemperatureInput,
    InventoryItemCreate,
    MaintenanceScheduleCreate,
    StockCountCreate,
    StockCountSubmit,
    StockMovementCreate,
    TheoreticalUsageLine,
    WorkOrderCreate,
    WorkOrderUpdate,
)

def _handle_service_errors(endpoint: Callable[..., object]) -> Callable[..., object]:
    @wraps(endpoint)
    async def wrapper(*args: object, **kwargs: object) -> object:
        try:
            return await endpoint(*args, **kwargs)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc).strip("'\"")) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return wrapper


class InventoryRouter(APIRouter):
    def add_api_route(self, path: str, endpoint: Callable[..., object], **kwargs: object) -> None:
        return super().add_api_route(path, _handle_service_errors(endpoint), **kwargs)


router = InventoryRouter(tags=["inventory"])


@router.get("/stock-items")
@ai_tool(
    description="Read current stock quantities, par levels, units, and below-par state",
    name="get_stock_items",
)
async def get_stock_items(
    below_par: bool = False,
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.get_stock_items(session, context.restaurant_id, below_par_only=below_par)


@router.post("/stock-items", status_code=201)
@ai_tool(description="Create a stock item", name="create_stock_item")
async def create_stock_item(
    payload: InventoryItemCreate,
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.create_stock_item(session, payload.model_dump(), context.restaurant_id)


@router.patch("/stock-items/{item_id}")
@ai_tool(description="Expose update_stock_item endpoint.", name="update_stock_item")
async def update_stock_item(
    item_id: int,
    changes: dict,
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.update_stock_item(
        session, item_id, changes, context.restaurant_id
    )


@router.get("/counts")
@ai_tool(description="Expose list_stock_counts endpoint.", name="list_stock_counts")
async def list_stock_counts(
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.list_stock_counts(session, restaurant_id=context.restaurant_id)


@router.post("/counts", status_code=201)
@ai_tool(description="Create a custom inventory count sheet", name="create_stock_count")
async def create_stock_count(
    payload: StockCountCreate,
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.create_count_sheet(session, payload.model_dump(), context.restaurant_id)


@router.get("/counts/{count_id}")
@ai_tool(description="Expose get_stock_count endpoint.", name="get_stock_count")
async def get_stock_count(count_id: int, session: AsyncSession = Depends(get_session)):
    return await service.get_stock_count(session, count_id)


@router.post("/counts/{count_id}/submit")
@ai_tool(description="Submit a digital stock count and record variances", name="submit_stock_count")
async def submit_stock_count(count_id: int, payload: StockCountSubmit, session: AsyncSession = Depends(get_session)):
    return await service.submit_count_sheet(session, count_id, payload.model_dump())


@router.post("/stock-movements", status_code=201)
@ai_tool(description="Record purchase, sale usage, waste, return, or correction movement", name="record_stock_movement")
async def record_stock_movement(
    payload: StockMovementCreate,
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.record_stock_movement(session, payload.model_dump(), context.restaurant_id)


@router.get("/stock-movements")
@ai_tool(description="Expose list_stock_movements endpoint.", name="list_stock_movements")
async def list_stock_movements(
    inventory_item_id: int | None = None,
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.get_stock_movements(session, inventory_item_id, context.restaurant_id)


@router.get("/stock-valuation")
@ai_tool(description="Read opening, closing, and changed inventory values", name="get_stock_valuation")
async def get_stock_valuation(
    period_start: str | None = None,
    period_end: str | None = None,
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    from datetime import datetime

    return await service.get_stock_valuation(
        session,
        context.restaurant_id,
        datetime.fromisoformat(period_start) if period_start else None,
        datetime.fromisoformat(period_end) if period_end else None,
    )


@router.get("/stock-variances")
@ai_tool(description="Read stock count discrepancies and potential waste", name="get_stock_variances")
async def get_stock_variances(
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.get_stock_variance(session, context.restaurant_id)


@router.post("/usage/comparison")
@ai_tool(description="Compare theoretical usage with actual inventory usage", name="compare_usage")
async def compare_usage(
    period_start: str,
    period_end: str,
    theoretical_lines: list[TheoreticalUsageLine] = [],
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    from datetime import datetime

    return await service.compare_actual_and_theoretical_usage(
        session,
        datetime.fromisoformat(period_start),
        datetime.fromisoformat(period_end),
        [line.model_dump() for line in theoretical_lines],
        context.restaurant_id,
    )


@router.get("/usage/report")
@ai_tool(description="Read food usage and waste cost for a period", name="get_usage_report")
async def get_usage_report(
    period_start: str,
    period_end: str,
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    from datetime import datetime

    return await service.get_food_usage_report(
        session,
        datetime.fromisoformat(period_start),
        datetime.fromisoformat(period_end),
        context.restaurant_id,
    )


@router.get("/reorder-suggestions")
@ai_tool(description="Read suggested ordering based on par and desired stock levels", name="get_reorder_suggestions")
async def get_reorder_suggestions(
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.get_reorder_suggestions(session, context.restaurant_id)


@router.get("/analysis")
@ai_tool(description="Read inventory value, category, location, and purchasing analysis", name="get_inventory_analysis")
async def get_inventory_analysis(
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.get_inventory_analysis(session, context.restaurant_id)


@router.get("/checklist/templates")
@ai_tool(description="Read checklist templates by outlet, department, shift, and recurrence", name="list_checklist_templates")
async def list_checklist_templates(
    template_type: str | None = None,
    outlet: str | None = None,
    department: str | None = None,
    shift: str | None = None,
    recurrence: str | None = None,
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.list_checklist_templates(
        session,
        template_type=template_type,
        outlet=outlet,
        department=department,
        shift=shift,
        recurrence=recurrence,
        restaurant_id=context.restaurant_id,
    )


@router.post("/checklist/templates", status_code=201)
@ai_tool(description="Create opening, closing, cleaning, safety, audit, or custom checklist", name="create_checklist_template")
async def create_checklist_template(
    payload: ChecklistTemplateCreate,
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.create_checklist_template(
        session, payload.model_dump(), context.restaurant_id
    )


@router.get("/checklist/templates/{template_id}")
@ai_tool(description="Expose get_checklist_template endpoint.", name="get_checklist_template")
async def get_checklist_template(template_id: int, session: AsyncSession = Depends(get_session)):
    return await service.get_checklist_template(session, template_id)


@router.post("/checklist/runs", status_code=201)
@ai_tool(description="Schedule a checklist run with ownership and due date", name="schedule_checklist_run")
async def schedule_checklist_run(
    payload: ChecklistRunCreate,
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.schedule_checklist_run(
        session, payload.model_dump(), context.restaurant_id
    )


@router.get("/checklist/runs")
@ai_tool(description="Read checklist and audit runs with ownership and status", name="list_checklist_runs")
async def list_checklist_runs(
    status: str | None = None,
    outlet: str | None = None,
    department: str | None = None,
    assigned_employee: str | None = None,
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.list_checklist_runs(
        session,
        status=status,
        outlet=outlet,
        department=department,
        assigned_employee=assigned_employee,
        restaurant_id=context.restaurant_id,
    )


@router.get("/checklist/runs/{run_id}")
@ai_tool(description="Expose get_checklist_run endpoint.", name="get_checklist_run")
async def get_checklist_run(run_id: int, session: AsyncSession = Depends(get_session)):
    return await service.get_checklist_run(session, run_id)


@router.post("/checklist/results", status_code=201)
@ai_tool(description="Submit a checklist result with optional temperature or photo evidence", name="submit_checklist_result")
async def submit_checklist_result(payload: ChecklistResultCreate, session: AsyncSession = Depends(get_session)):
    return await service.submit_checklist_result(session, payload.model_dump())


@router.post("/checklist/runs/{run_id}/close")
@ai_tool(description="Close a checklist or audit and calculate its score", name="close_checklist_run")
async def close_checklist_run(run_id: int, session: AsyncSession = Depends(get_session)):
    return await service.close_checklist_run(session, run_id)


@router.get("/checklist/alerts")
@ai_tool(description="Read missed checklist tasks, reminders, and escalations", name="get_checklist_alerts")
async def get_checklist_alerts(
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.get_checklist_alerts(session, context.restaurant_id)


@router.post("/corrective-actions", status_code=201)
@ai_tool(description="Create a corrective action with an owner and due date", name="create_corrective_action")
async def create_corrective_action(payload: CorrectiveActionCreate, session: AsyncSession = Depends(get_session)):
    return await service.create_corrective_action(session, payload.model_dump())


@router.patch("/corrective-actions/{action_id}")
@ai_tool(description="Expose update_corrective_action endpoint.", name="update_corrective_action")
async def update_corrective_action(action_id: int, payload: CorrectiveActionUpdate, session: AsyncSession = Depends(get_session)):
    return await service.update_corrective_action(session, action_id, payload.model_dump(exclude_unset=True))


@router.post("/corrective-actions/{action_id}/confirm-closure")
@ai_tool(description="Confirm that a corrective action is closed", name="confirm_corrective_action")
async def confirm_corrective_action(action_id: int, closed_by: str, session: AsyncSession = Depends(get_session)):
    return await service.confirm_corrective_action_closed(session, action_id, closed_by)


@router.get("/audits/history")
@ai_tool(description="Read evidence-based audit history and scores", name="get_audit_history")
async def get_audit_history(
    outlet: str | None = None,
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.get_audit_history(session, context.restaurant_id, outlet)


@router.get("/audits/outlet-comparison")
@ai_tool(description="Compare audit scores between outlets", name="compare_audit_outlets")
async def compare_audit_outlets(
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.compare_audit_outlets(session, context.restaurant_id)


@router.get("/audits/recurring-failures")
@ai_tool(description="Read recurring non-compliance patterns", name="get_recurring_failures")
async def get_recurring_failures(
    minimum_count: int = 2,
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.get_recurring_failures(
        session, context.restaurant_id, minimum_count
    )


@router.get("/training/recommendations")
@ai_tool(description="Read SOP training recommendations based on repeated mistakes", name="get_training_recommendations")
async def get_training_recommendations(
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.get_training_recommendations(
        session, context.restaurant_id
    )


@router.get("/equipment")
@ai_tool(description="Read equipment registers, contracts, monitoring, and work orders", name="list_equipment")
async def list_equipment(
    outlet: str | None = None,
    category: str | None = None,
    status: str | None = None,
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.list_equipment(
        session,
        outlet=outlet,
        category=category,
        status=status,
        restaurant_id=context.restaurant_id,
    )


@router.post("/equipment", status_code=201)
@ai_tool(description="Register an equipment asset", name="register_equipment")
async def register_equipment(
    payload: EquipmentCreate,
    session: AsyncSession = Depends(get_session),
    context: RequestContext = Depends(get_request_context),
):
    return await service.register_equipment(
        session, payload.model_dump(), context.restaurant_id
    )


@router.patch("/equipment/{equipment_id}")
@ai_tool(description="Expose update_equipment endpoint.", name="update_equipment")
async def update_equipment(equipment_id: int, changes: dict, session: AsyncSession = Depends(get_session)):
    return await service.update_equipment(session, equipment_id, changes)


@router.post("/equipment/contracts", status_code=201)
@ai_tool(description="Attach a maintenance contract or warranty", name="add_equipment_contract")
async def add_equipment_contract(payload: EquipmentContractCreate, session: AsyncSession = Depends(get_session)):
    return await service.add_equipment_contract(session, payload.model_dump())


@router.post("/equipment/temperature-logs", status_code=201)
@ai_tool(description="Record a chiller or freezer temperature reading", name="record_equipment_temperature")
async def record_equipment_temperature(payload: EquipmentTemperatureInput, session: AsyncSession = Depends(get_session)):
    return await service.record_equipment_temperature(session, payload.model_dump())


@router.post("/equipment/maintenance-schedules", status_code=201)
@ai_tool(description="Create a preventive maintenance schedule", name="create_maintenance_schedule")
async def create_maintenance_schedule(payload: MaintenanceScheduleCreate, session: AsyncSession = Depends(get_session)):
    return await service.create_maintenance_schedule(session, payload.model_dump())


@router.post("/equipment/breakdowns", status_code=201)
@ai_tool(description="Report an equipment breakdown and open a repair work order", name="report_breakdown")
async def report_breakdown(payload: WorkOrderCreate, session: AsyncSession = Depends(get_session)):
    return await service.report_breakdown(session, payload.model_dump())


@router.post("/equipment/work-orders", status_code=201)
@ai_tool(description="Create an equipment work order", name="create_work_order")
async def create_work_order(payload: WorkOrderCreate, session: AsyncSession = Depends(get_session)):
    return await service.create_work_order(session, payload.model_dump())


@router.patch("/equipment/work-orders/{work_order_id}")
@ai_tool(description="Expose update_work_order endpoint.", name="update_work_order")
async def update_work_order(work_order_id: int, payload: WorkOrderUpdate, session: AsyncSession = Depends(get_session)):
    return await service.update_work_order(session, work_order_id, payload.model_dump(exclude_unset=True))


@router.post("/equipment/work-orders/{work_order_id}/escalate")
@ai_tool(description="Escalate an unresolved maintenance work order", name="escalate_work_order")
async def escalate_work_order(work_order_id: int, session: AsyncSession = Depends(get_session)):
    return await service.escalate_work_order(session, work_order_id)


@router.get("/equipment/work-orders")
@ai_tool(description="Read repair deadlines, status, and assigned work orders", name="list_work_orders")
async def list_work_orders(
    equipment_id: int | None = None,
    status: str | None = None,
    assigned_to: str | None = None,
    session: AsyncSession = Depends(get_session),
):
    return await service.list_work_orders(session, equipment_id=equipment_id, status=status, assigned_to=assigned_to)


@router.get("/equipment/repeat-faults")
@ai_tool(description="Read repeat faults and repair-versus-replace guidance", name="get_repeat_fault_analysis")
async def get_repeat_fault_analysis(equipment_id: int, session: AsyncSession = Depends(get_session)):
    return await service.get_repeat_fault_analysis(session, equipment_id)
