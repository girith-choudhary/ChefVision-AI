import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import asyncpg
import httpx
import jwt
from sqlalchemy import select, text

from app.core.context import (
    RequestContext,
    reset_current_request_context,
    set_current_request_context,
)
from app.core.db import SessionLocal
from app.main import app
from app.services.traces import service as trace_service
from app.services.traces.models import AIConversation, AIMessage
from tests.auth_support import database_settings, permission_keys


async def _create_fixture(email_prefix: str):
    connection = await asyncpg.connect(**database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        restaurant_ids = []
        for suffix in ("A", "B"):
            restaurant_ids.append(
                await connection.fetchval(
                    "INSERT INTO restaurants (name) VALUES ($1) RETURNING id",
                    f"Trace Scope {suffix} {uuid.uuid4().hex[:8]}",
                )
            )
        user_id = await connection.fetchval(
            "INSERT INTO users (email) VALUES ($1) RETURNING id",
            f"{email_prefix}@example.test",
        )
        membership_id = await connection.fetchval(
            "INSERT INTO restaurant_memberships (user_id, restaurant_id, role) "
            "VALUES ($1, $2, 'manager') RETURNING id",
            user_id,
            restaurant_ids[0],
        )
        await connection.execute(
            "INSERT INTO membership_permissions "
            "(restaurant_id, membership_id, permission_key, effect, granted_by) "
            "SELECT $1, $2, permission_key, 'allow', $3 "
            "FROM unnest($4::text[]) AS permission_key",
            restaurant_ids[0],
            membership_id,
            user_id,
            permission_keys(),
        )

        fixture = {}
        for key, restaurant_id in zip(("a", "b"), restaurant_ids):
            conversation_id = uuid.uuid4()
            await connection.execute(
                "INSERT INTO ai_conversations (id, restaurant_id, channel, title, metadata) "
                "VALUES ($1, $2, 'chat', $3, '{}'::jsonb)",
                conversation_id,
                restaurant_id,
                f"{key} tenant session",
            )
            message_id = uuid.uuid4()
            await connection.execute(
                "INSERT INTO ai_messages "
                "(id, conversation_id, role, content, artifact_ids, metadata) "
                "VALUES ($1, $2, 'user', $3, '{}'::uuid[], '{}'::jsonb)",
                message_id,
                conversation_id,
                f"{key} tenant prompt",
            )
            trace_id = uuid.uuid4()
            await connection.execute(
                "INSERT INTO ai_traces "
                "(id, conversation_id, input_message_id, input_artifact_ids, "
                "output_artifact_ids, status, environment, metadata) "
                "VALUES ($1, $2, $3, '{}'::uuid[], '{}'::uuid[], 'error', 'test', '{}'::jsonb)",
                trace_id,
                conversation_id,
                message_id,
            )
            fixture[key] = {
                "restaurant_id": restaurant_id,
                "conversation_id": conversation_id,
                "message_id": message_id,
                "trace_id": trace_id,
            }
        return user_id, fixture
    finally:
        await connection.close()


async def _delete_fixture(user_id: int, restaurant_ids: list[int]) -> None:
    connection = await asyncpg.connect(**database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        conversation_filter = (
            "SELECT id FROM ai_conversations WHERE restaurant_id = ANY($1::bigint[])"
        )
        await connection.execute(
            "DELETE FROM ai_scores WHERE trace_id IN ("
            "SELECT id FROM ai_traces WHERE conversation_id IN (" + conversation_filter + "))",
            restaurant_ids,
        )
        await connection.execute(
            "DELETE FROM ai_spans WHERE trace_id IN ("
            "SELECT id FROM ai_traces WHERE conversation_id IN (" + conversation_filter + "))",
            restaurant_ids,
        )
        await connection.execute(
            "DELETE FROM ai_traces WHERE conversation_id IN (" + conversation_filter + ")",
            restaurant_ids,
        )
        await connection.execute(
            "DELETE FROM ai_messages WHERE conversation_id IN (" + conversation_filter + ")",
            restaurant_ids,
        )
        await connection.execute(
            "DELETE FROM ai_conversations WHERE restaurant_id = ANY($1::bigint[])",
            restaurant_ids,
        )
        await connection.execute(
            "DELETE FROM audit_log WHERE restaurant_id = ANY($1::bigint[]) OR user_id = $2",
            restaurant_ids,
            user_id,
        )
        await connection.execute(
            "DELETE FROM membership_permissions WHERE membership_id IN ("
            "SELECT id FROM restaurant_memberships WHERE user_id = $1)",
            user_id,
        )
        await connection.execute(
            "DELETE FROM restaurant_memberships WHERE user_id = $1", user_id
        )
        await connection.execute("DELETE FROM users WHERE id = $1", user_id)
        await connection.execute(
            "DELETE FROM restaurants WHERE id = ANY($1::bigint[])", restaurant_ids
        )
    finally:
        await connection.close()


def _token(user_id: int, secret: str) -> str:
    return jwt.encode(
        {"sub": str(user_id), "exp": datetime.now(UTC) + timedelta(minutes=5)},
        secret,
        algorithm="HS256",
    )


def test_sessions_and_traces_are_scoped_to_current_restaurant(monkeypatch):
    secret = "trace-scope-test-secret-at-least-32-bytes"
    monkeypatch.setattr(app.state.settings, "auth_jwt_secret", secret)
    monkeypatch.setattr(app.state.settings, "auth_jwt_algorithm", "HS256")
    monkeypatch.setattr(app.state.settings, "auth_jwt_issuer", "")
    monkeypatch.setattr(app.state.settings, "auth_jwt_audience", "")
    email_prefix = f"trace-scope-{uuid.uuid4().hex}"

    async def scenario():
        user_id, fixture = await _create_fixture(email_prefix)
        token = _token(user_id, secret)
        restaurant_ids = [fixture["a"]["restaurant_id"], fixture["b"]["restaurant_id"]]
        try:
            headers_a = {"Authorization": f"Bearer {token}"}
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                sessions = await client.get("/assistant/sessions", headers=headers_a)
                assert sessions.status_code == 200, sessions.text
                session_ids = {item["id"] for item in sessions.json()}
                assert str(fixture["a"]["conversation_id"]) in session_ids
                assert str(fixture["b"]["conversation_id"]) not in session_ids

                infer = await client.post(
                    f"/assistant/sessions/{fixture['b']['conversation_id']}/infer-title",
                    headers=headers_a,
                )
                assert infer.status_code == 200, infer.text
                assert infer.json()["title"] is None

                traces = await client.get("/traces?limit=200", headers=headers_a)
                assert traces.status_code == 200, traces.text
                trace_ids = {item["id"] for item in traces.json()}
                assert trace_ids == {str(fixture["a"]["trace_id"])}

                data_traces = await client.get("/data/traces?limit=200", headers=headers_a)
                assert data_traces.status_code == 200, data_traces.text
                payload = data_traces.json()
                assert payload["total"] == 1
                assert [str(item["id"]) for item in payload["traces"]] == [
                    str(fixture["a"]["trace_id"])
                ]

                foreign_trace = await client.get(
                    f"/data/traces/{fixture['b']['trace_id']}", headers=headers_a
                )
                assert foreign_trace.status_code == 404, foreign_trace.text

                summary = await client.get(
                    "/data/uptime/summary?window_hours=24", headers=headers_a
                )
                assert summary.status_code == 200, summary.text
                assert summary.json()["total_traces"] == 1

                incidents = await client.get(
                    "/data/uptime/incidents?limit=100", headers=headers_a
                )
                assert incidents.status_code == 200, incidents.text
                assert [str(item["id"]) for item in incidents.json()] == [
                    str(fixture["a"]["trace_id"])
                ]

                # A foreign session id must not be appended to; a fresh session
                # owned by the current restaurant is created instead.
                context = RequestContext(
                    user_id=user_id,
                    restaurant_id=fixture["a"]["restaurant_id"],
                    roles=frozenset({"manager"}),
                    request_id="trace-scope-test",
                )
                token_handle = set_current_request_context(context)
                try:
                    async with SessionLocal() as session:
                        trace_context = await trace_service.start_chat_turn(
                            session,
                            "cross tenant attempt",
                            conversation_id=fixture["b"]["conversation_id"],
                        )
                        assert trace_context is not None
                        assert trace_context.conversation_id != fixture["b"]["conversation_id"]
                        owner = await session.scalar(
                            select(AIConversation.restaurant_id).where(
                                AIConversation.id == trace_context.conversation_id
                            )
                        )
                        assert owner == fixture["a"]["restaurant_id"]
                finally:
                    reset_current_request_context(token_handle)

                # RLS hides the other tenant's rows from the runtime connection.
                async with SessionLocal() as session:
                    await session.execute(
                        text("SELECT set_config('app.restaurant_id', :restaurant_id, true)"),
                        {"restaurant_id": str(fixture["a"]["restaurant_id"])},
                    )
                    visible = (
                        await session.scalars(select(AIConversation))
                    ).all()
                    assert {row.restaurant_id for row in visible} == {
                        fixture["a"]["restaurant_id"]
                    }
                    # The runtime role cannot opt out of RLS with the legacy GUC.
                    await session.execute(
                        text("SELECT set_config('app.bypass_rls', 'on', true)")
                    )
                    still_scoped = (
                        await session.scalars(select(AIConversation))
                    ).all()
                    assert {row.restaurant_id for row in still_scoped} == {
                        fixture["a"]["restaurant_id"]
                    }

                # The foreign conversation was not appended to.
                admin = await asyncpg.connect(**database_settings())
                try:
                    await admin.execute(
                        "SELECT set_config('app.bypass_rls', 'on', false)"
                    )
                    foreign_messages = await admin.fetchval(
                        "SELECT count(*) FROM ai_messages WHERE conversation_id = $1",
                        fixture["b"]["conversation_id"],
                    )
                    assert foreign_messages == 1
                finally:
                    await admin.close()
        finally:
            await _delete_fixture(user_id, restaurant_ids)

    asyncio.run(scenario())
