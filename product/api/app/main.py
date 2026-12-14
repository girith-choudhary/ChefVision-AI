from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.db import Base, SessionLocal, engine
from app.services import assistant, data
from app.services.agents import models as agents_models  # noqa: F401 — registers tables
from app.services.agents.core.rabbitmq import start_consumer, stop_consumer
from app.services.agents.core.redis_runtime import close_redis, connect_redis, get_redis
from app.services.agents.core.scheduler import start_scheduler, stop_scheduler
from app.services.agents.core.worker import start_worker as start_redis_worker
from app.services.agents.core.worker import stop_worker as stop_redis_worker
from app.services.agents.router import router as agents_router
from app.services.assistant.router import router as assistant_router
from app.services.assistant.live_router import router as live_segmentation_router
from app.services.data.router import router as data_router
from app.services.inventory import models as inventory_models  # noqa: F401 — registers tables
from app.services.inventory.router import router as inventory_router
from app.services.inventory.service import seed_if_empty
from app.services.llm.decision.router import router as llm_decision_router
from app.services.llm.kernel.router import router as llm_kernel_router
from app.services.menu import models as menu_models  # noqa: F401 — registers tables
from app.services.system.router import router as system_router
from app.services.system.router import health_router
from app.services.traces import models as traces_models  # noqa: F401 — registers tables
from app.services.traces.router import router as traces_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Dev convenience: create tables and seed the first run. Alembic later.
    # The app boots even without a reachable database (endpoints that need
    # one will fail per-request until DATABASE_URL points somewhere live).
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with SessionLocal() as session:
            seeded = await seed_if_empty(session)
            if seeded:
                print(f"Seeded {seeded} inventory items")
    except Exception as exc:  # app still boots without a database
        print(f"Database not reachable — running without persistence: {exc}")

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

app.include_router(inventory_router, prefix="/inventory")
app.include_router(data_router, prefix="/data")
app.include_router(assistant_router, prefix="/assistant")
app.include_router(live_segmentation_router, prefix="/assistant")
app.include_router(llm_decision_router, prefix="/llm/decision")
app.include_router(llm_kernel_router, prefix="/llm/kernel")
from app.services.accounting.router import router as accounting_router
app.include_router(accounting_router, prefix="/accounting")
from app.services.menu.router import router as menu_router
app.include_router(menu_router, prefix="/menu")
from app.services.forecasting.router import router as forecasting_router
app.include_router(forecasting_router, prefix="/forecasting")
from app.services.timesheet.router import router as timesheet_router
from app.services.timesheet import models as timesheet_models  # noqa: F401 — registers tables
app.include_router(timesheet_router, prefix="/timesheet")
app.include_router(system_router, prefix="/system")
app.include_router(traces_router)
app.include_router(agents_router, prefix="/agents")


app.include_router(health_router)
