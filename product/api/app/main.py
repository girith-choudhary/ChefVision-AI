from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.auth import get_authenticated_user, get_request_context
from app.core.config import settings
from app.core.db import assert_unprivileged_runtime_role, engine
from app.core.route_policies import catalog_for_app
from app.services import assistant, data
from app.services.access import models as access_models  # noqa: F401 — registers tables
from app.services.access.bootstrap import bootstrap_access
from app.services.access.router import router as access_router
from app.services.agents import models as agents_models  # noqa: F401 — registers tables
from app.services.agents.core.rabbitmq import start_consumer, stop_consumer
from app.services.agents.core.redis_runtime import close_redis, connect_redis, get_redis
from app.services.agents.core.scheduler import start_scheduler, stop_scheduler
from app.services.agents.core.worker import start_worker as start_redis_worker
from app.services.agents.core.worker import stop_worker as stop_redis_worker
from app.services.agents.router import router as agents_router
from app.services.assistant.router import router as assistant_router
from app.services.checklists import models as checklists_models  # noqa: F401 — registers tables
from app.services.checklists.router import router as checklists_router
from app.services.checklists.scheduler import (
    start_scheduler as start_checklists_scheduler,
    stop_scheduler as stop_checklists_scheduler,
)
from app.services.assistant.live_router import router as live_segmentation_router
from app.services.auth.router import router as auth_router
from app.services.data.router import router as data_router
from app.services.inventory import models as inventory_models  # noqa: F401 — registers tables
from app.services.inventory.router import router as inventory_router
from app.services.llm.decision.router import router as llm_decision_router
from app.services.llm.kernel.router import router as llm_kernel_router
from app.services.menu import models as menu_models  # noqa: F401 — registers tables
from app.services.onboarding import models as onboarding_models  # noqa: F401 — registers tables
from app.services.onboarding.router import router as onboarding_router
from app.services.system.router import router as system_router
from app.services.system.router import health_router
from app.services.traces import models as traces_models  # noqa: F401 — registers tables
from app.services.traces.router import router as traces_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await assert_unprivileged_runtime_role()
    await bootstrap_access(sorted(catalog_for_app(app)))
    if settings.checklists_scheduler_enabled:
        await start_checklists_scheduler()
    if settings.agents_runtime_enabled:
        await connect_redis()
        await start_redis_worker()
        if settings.agents_temporal_enabled:
            from app.services.agents.core.temporal import start_worker as start_temporal_worker

            await start_temporal_worker()
        if settings.agents_rabbit_consumer_enabled:
            await start_consumer()
        if settings.agents_scheduler_enabled:
            await start_scheduler()

    yield
    if settings.checklists_scheduler_enabled:
        await stop_checklists_scheduler()
    if settings.agents_runtime_enabled:
        await stop_scheduler()
        await stop_consumer()
        if settings.agents_temporal_enabled:
            from app.services.agents.core.temporal import stop_worker as stop_temporal_worker

            await stop_temporal_worker()
        await stop_redis_worker()
    if get_redis() is not None:
        await close_redis()
    await engine.dispose()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.state.settings = settings

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/auth")
app.include_router(
    onboarding_router,
    prefix="/onboarding",
    dependencies=[Depends(get_authenticated_user)],
)
app.include_router(access_router, prefix="/access", dependencies=[Depends(get_request_context)])
app.include_router(inventory_router, prefix="/inventory", dependencies=[Depends(get_request_context)])
app.include_router(data_router, prefix="/data", dependencies=[Depends(get_request_context)])
app.include_router(assistant_router, prefix="/assistant", dependencies=[Depends(get_request_context)])
app.include_router(live_segmentation_router, prefix="/assistant", dependencies=[Depends(get_request_context)])
app.include_router(llm_decision_router, prefix="/llm/decision", dependencies=[Depends(get_request_context)])
app.include_router(llm_kernel_router, prefix="/llm/kernel", dependencies=[Depends(get_request_context)])
from app.services.accounting.router import router as accounting_router
app.include_router(accounting_router, prefix="/accounting", dependencies=[Depends(get_request_context)])
from app.services.menu.router import router as menu_router
app.include_router(menu_router, prefix="/menu", dependencies=[Depends(get_request_context)])
from app.services.forecasting.router import router as forecasting_router
app.include_router(forecasting_router, prefix="/forecasting", dependencies=[Depends(get_request_context)])
from app.services.timesheet.router import router as timesheet_router
from app.services.timesheet import models as timesheet_models  # noqa: F401 — registers tables
app.include_router(timesheet_router, prefix="/timesheet", dependencies=[Depends(get_request_context)])
app.include_router(checklists_router, prefix="/checklists", dependencies=[Depends(get_request_context)])
app.include_router(system_router, prefix="/system", dependencies=[Depends(get_request_context)])
app.include_router(traces_router, dependencies=[Depends(get_request_context)])
app.include_router(agents_router, prefix="/agents", dependencies=[Depends(get_request_context)])


app.include_router(health_router)
