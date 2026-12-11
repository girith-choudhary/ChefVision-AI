from typing import Any

from temporalio import activity


@activity.defn
async def execute_agent_activity(job: dict[str, Any]) -> dict[str, Any]:
    from app.services.agents.core.runtime import execute_run

    return await execute_run(job["run_id"])
