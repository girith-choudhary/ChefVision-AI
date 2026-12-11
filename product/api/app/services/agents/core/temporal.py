import asyncio
import logging
from datetime import timedelta
from typing import Any

from temporalio import workflow

MAX_ATTEMPTS = 3

logger = logging.getLogger(__name__)
_client: Any | None = None
_worker_task: asyncio.Task | None = None

class AgentWorkflow:
    @workflow.defn
    @workflow.run
    async def run(self, job: dict[str, Any]) -> dict[str, Any]:
        from app.services.agents.core.activities import execute_agent_activity

        with workflow.unsafe.imports_passed_through():
            return await workflow.execute_activity(
                execute_agent_activity,
                job,
                start_to_close_timeout=timedelta(minutes=30),
                retry_policy=workflow.RetryPolicy(
                    maximum_attempts=MAX_ATTEMPTS,
                ),
            )


async def connect_temporal() -> Any | None:
    global _client
    if _client is not None:
        return _client
    try:
        from temporalio.client import Client

        _client = await Client.connect(
            settings.temporal_host,
            namespace=settings.temporal_namespace,
        )
        logger.info("Connected to Temporal")
        return _client
    except Exception as exc:
        logger.warning("Temporal unavailable: %s", exc)
        return None


async def start_workflow(job: dict[str, Any]) -> bool:
    from app.core.config import settings

    client = await connect_temporal()
    if client is None:
        return False
    await client.start_workflow(
        AgentWorkflow.run,
        job,
        id=f"agent-run:{job['run_id']}",
        task_queue=settings.temporal_task_queue,
    )
    return True


async def start_worker() -> None:
    global _worker_task
    from app.core.config import settings

    client = await connect_temporal()
    if client is None:
        return

    async def run_worker() -> None:
        from temporalio.worker import Worker

        from app.services.agents.core.activities import execute_agent_activity

        worker = Worker(
            client,
            task_queue=settings.temporal_task_queue,
            workflows=[AgentWorkflow],
            activities=[execute_agent_activity],
        )
        logger.info("Starting Temporal agent worker")
        await worker.run()

    _worker_task = asyncio.create_task(run_worker(), name="agents-temporal-worker")


async def stop_worker() -> None:
    global _worker_task, _client
    if _worker_task is not None:
        _worker_task.cancel()
        try:
            await _worker_task
        except asyncio.CancelledError:
            pass
        _worker_task = None
    if _client is not None:
        _client = None
