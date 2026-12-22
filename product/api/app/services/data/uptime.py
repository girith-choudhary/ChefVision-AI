"""Uptime and health rollups derived from AI trace outcomes."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def uptime_summary(
    session: AsyncSession, *, restaurant_id: int, window_hours: int
) -> dict:
    """Return observed success rate, latency, and error counts for a window."""
    result = await session.execute(
        text(
            "SELECT COUNT(*) AS total_traces, "
            "COUNT(*) FILTER (WHERE status = 'success') AS successful_traces, "
            "COUNT(*) FILTER (WHERE status = 'error') AS failed_traces, "
            "COUNT(*) FILTER (WHERE status = 'running') AS running_traces, "
            "COUNT(*) FILTER (WHERE completed_at IS NOT NULL) AS completed_traces, "
            "AVG(latency_ms)::numeric AS average_latency_ms, "
            "PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95_latency_ms "
            "FROM ai_traces WHERE started_at >= NOW() - make_interval(hours => :hours) "
            "AND conversation_id IN ("
            "SELECT id FROM ai_conversations WHERE restaurant_id = :restaurant_id)"
        ),
        {"hours": window_hours, "restaurant_id": restaurant_id},
    )
    row = dict(result.mappings().one())
    completed = int(row["completed_traces"] or 0)
    failed = int(row["failed_traces"] or 0)
    observed_uptime = round((completed - failed) / completed * 100, 4) if completed else 100.0
    return {"window_hours": window_hours, **row, "observed_uptime_percent": observed_uptime}


async def uptime_history(
    session: AsyncSession, *, restaurant_id: int, window_hours: int, bucket: str
) -> list[dict]:
    """Return trace health aggregated by hour or day."""
    result = await session.execute(
        text(
            "SELECT date_trunc(:bucket, started_at) AS bucket_start, COUNT(*) AS total_traces, "
            "COUNT(*) FILTER (WHERE status = 'success') AS successful_traces, "
            "COUNT(*) FILTER (WHERE status = 'error') AS failed_traces, "
            "COUNT(*) FILTER (WHERE status = 'running') AS running_traces, "
            "AVG(latency_ms)::numeric AS average_latency_ms "
            "FROM ai_traces WHERE started_at >= NOW() - make_interval(hours => :hours) "
            "AND conversation_id IN ("
            "SELECT id FROM ai_conversations WHERE restaurant_id = :restaurant_id) "
            "GROUP BY bucket_start ORDER BY bucket_start"
        ),
        {"bucket": bucket, "hours": window_hours, "restaurant_id": restaurant_id},
    )
    rows = []
    for mapping in result.mappings():
        row = dict(mapping)
        completed = int(row["successful_traces"]) + int(row["failed_traces"])
        failed = int(row["failed_traces"])
        row["observed_uptime_percent"] = (
            round((completed - failed) / completed * 100, 4) if completed else 100.0
        )
        rows.append(row)
    return rows


async def recent_incidents(
    session: AsyncSession, *, restaurant_id: int, limit: int
) -> list[dict]:
    """Return the newest failed traces as operational incidents."""
    result = await session.execute(
        text(
            "SELECT id, status, started_at, completed_at, latency_ms, environment, "
            "app_version, metadata FROM ai_traces WHERE status = 'error' "
            "AND conversation_id IN ("
            "SELECT id FROM ai_conversations WHERE restaurant_id = :restaurant_id) "
            "ORDER BY started_at DESC LIMIT :limit"
        ),
        {"limit": limit, "restaurant_id": restaurant_id},
    )
    return [dict(row._mapping) for row in result]
