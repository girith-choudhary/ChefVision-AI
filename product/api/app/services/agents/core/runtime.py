import json
import uuid

from sqlalchemy import select

from app.core.db import SessionLocal
from app.services.agents.core.executor import execute_spec
from app.services.agents.core.redis_runtime import get_redis
from app.services.agents.models import AgentDefinition, AgentDefinitionVersion, AgentRun
from app.services.agents.schemas import AgentSpec


async def publish_progress(run_id: str, status: str, data: dict) -> None:
    try:
        redis = get_redis()
        if redis is not None:
            await redis.publish(
                f"agents:progress:{run_id}",
                json.dumps({"status": status, **data}, default=str),
            )
            await redis.hset(
                "agents:run_status",
                run_id,
                json.dumps({"status": status, **data}, default=str),
            )
    except Exception:
        pass


async def execute_run(run_id: str, max_attempts: int = 1) -> dict:
    run_uuid = uuid.UUID(run_id)
    async with SessionLocal() as session:
        run = await session.get(AgentRun, run_uuid)
        if run is None:
            raise RuntimeError(f"Agent run not found: {run_id}")
        if run.status not in {"queued", "running"}:
            return {"run_id": run_id, "status": run.status}

        definition = await session.scalar(
            select(AgentDefinition).where(AgentDefinition.name == run.name)
        )
        if definition is None:
            run.status = "failed"
            run.error = f"Unknown agent: {run.name}"
            await session.commit()
            raise RuntimeError(run.error)

        version = await session.scalar(
            select(AgentDefinitionVersion)
            .where(AgentDefinitionVersion.definition_id == definition.id)
            .order_by(AgentDefinitionVersion.version.desc())
            .limit(1)
        )
        if version is None:
            run.status = "failed"
            run.error = f"Agent has no spec version: {run.name}"
            await session.commit()
            raise RuntimeError(run.error)

        run.status = "running"
        run.attempts += 1
        await session.commit()
        await publish_progress(run_id, "running", {})

        try:
            spec = AgentSpec.model_validate(version.spec)
            result = await execute_spec(
                spec,
                run_id,
                run.restaurant_id,
                run.payload or {},
            )
            run.status = "succeeded"
            run.result = result
            run.error = None
            await session.commit()
            await publish_progress(run_id, "succeeded", {"result": result})
            return {"run_id": run_id, "status": "succeeded", "result": result}
        except Exception as exc:
            run.status = "failed" if run.attempts >= max_attempts else "queued"
            run.error = str(exc)
            await session.commit()
            await publish_progress(run_id, run.status, {"error": str(exc)})
            raise
