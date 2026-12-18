"""Checklist definition validation, execution helpers, and tenant behavior."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import UTC, datetime, timedelta

import asyncpg
import httpx
import jwt
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import text

from app.core.db import SessionLocal
from app.core.route_policies import policy_for
from app.main import app
from app.services.checklists import service
from app.services.checklists.schemas import (
    AssignmentCreate,
    ChecklistDefinitionDocument,
    ChecklistStep,
    StepCondition,
)
from app.services.checklists.service import (
    _condition_met,
    _render,
    _validate_responses,
)
from app.services.checklists import scheduler
from app.services.checklists.scheduler import cron_matches
from tests.auth_support import database_settings, permission_keys


def _definition(**overrides) -> dict:
    data = {
        "schema_version": 1,
        "name": "Opening checklist",
        "steps": [
            {
                "id": "walk-in",
                "title": "Check the walk-in",
                "inputs": [
                    {
                        "type": "number",
                        "key": "temperature",
                        "label": "Temperature",
                        "unit": "F",
                        "min": 32,
                        "max": 41,
                        "required": True,
                    }
                ],
            }
        ],
    }
    data.update(overrides)
    return data


def _parse(**overrides) -> ChecklistDefinitionDocument:
    return ChecklistDefinitionDocument.model_validate(_definition(**overrides))


def _step(**overrides) -> ChecklistStep:
    data = {
        "id": "step",
        "title": "Step",
        "inputs": [
            {"type": "number", "key": "n", "required": True, "min": 0, "max": 10}
        ],
    }
    data.update(overrides)
    return ChecklistStep.model_validate(data)


# ---------------------------------------------------------------------------
# Definition validation (no database)
# ---------------------------------------------------------------------------


def test_valid_definition_round_trips():
    document = _parse()
    assert document.steps[0].id == "walk-in"
    assert (
        ChecklistDefinitionDocument.model_validate(document.model_dump(mode="json"))
        == document
    )


@pytest.mark.parametrize("version", [0, 2])
def test_unknown_schema_version_is_rejected(version):
    with pytest.raises(ValidationError):
        _parse(schema_version=version)


def test_duplicate_step_ids_are_rejected():
    with pytest.raises(ValidationError):
        _parse(
            steps=[
                {"id": "same", "title": "One"},
                {"id": "same", "title": "Two"},
            ]
        )


def test_depends_on_must_reference_a_step():
    with pytest.raises(ValidationError):
        _parse(steps=[{"id": "a", "title": "A", "depends_on": ["ghost"]}])


def test_depends_on_cycles_are_rejected():
    with pytest.raises(ValidationError):
        _parse(
            steps=[
                {"id": "a", "title": "A", "depends_on": ["b"]},
                {"id": "b", "title": "B", "depends_on": ["a"]},
            ]
        )


def test_condition_must_reference_a_step():
    with pytest.raises(ValidationError):
        _parse(
            steps=[
                {
                    "id": "a",
                    "title": "A",
                    "condition": {
                        "step_id": "ghost",
                        "input_key": "x",
                        "operator": "eq",
                        "value": 1,
                    },
                }
            ]
        )


@pytest.mark.parametrize(
    "path",
    [
        "https://evil.example/x",
        "//evil.example/x",
        "inventory/stock",
        "http:/evil.example",
        "\\\\evil.example/x",
    ],
)
def test_endpoint_actions_reject_non_relative_paths(path):
    with pytest.raises(ValidationError):
        _parse(
            steps=[
                {
                    "id": "call",
                    "title": "Call",
                    "action": {"type": "endpoint", "method": "POST", "path": path},
                }
            ]
        )


def test_endpoint_action_accepts_relative_path():
    document = _parse(
        steps=[
            {
                "id": "call",
                "title": "Call",
                "action": {
                    "type": "endpoint",
                    "method": "POST",
                    "path": "/inventory/equipment/temperature-logs",
                    "body": {"equipment_id": 1},
                },
            }
        ]
    )
    assert document.steps[0].action.path == "/inventory/equipment/temperature-logs"


def test_endpoint_action_requires_method_and_path():
    with pytest.raises(ValidationError):
        _parse(
            steps=[
                {"id": "call", "title": "Call", "action": {"type": "endpoint"}}
            ]
        )


def test_non_endpoint_action_cannot_set_request_fields():
    with pytest.raises(ValidationError):
        _parse(
            steps=[
                {
                    "id": "call",
                    "title": "Call",
                    "action": {"type": "task", "path": "/inventory"},
                }
            ]
        )


@pytest.mark.parametrize(
    "item",
    [
        {"type": "number", "key": "n", "min": 10, "max": 5},
        {"type": "text", "key": "t", "max_items": 2},
        {"type": "check", "key": "c", "unit": "F"},
        {"type": "voice", "key": "v", "placeholder": "x"},
    ],
)
def test_input_type_specific_fields_are_enforced(item):
    with pytest.raises(ValidationError):
        _parse(steps=[{"id": "a", "title": "A", "inputs": [item]}])


def test_duplicate_input_keys_are_rejected():
    with pytest.raises(ValidationError):
        _parse(
            steps=[
                {
                    "id": "a",
                    "title": "A",
                    "inputs": [
                        {"type": "text", "key": "note"},
                        {"type": "voice", "key": "note"},
                    ],
                }
            ]
        )


@pytest.mark.parametrize(
    "assignment",
    [
        {"scope": "restaurant", "role_id": 1},
        {"scope": "role", "membership_id": 1},
        {"scope": "membership", "role_id": 1},
    ],
)
def test_assignment_scopes_are_consistent(assignment):
    with pytest.raises(ValidationError):
        _parse(assignment=assignment)


@pytest.mark.parametrize("payload", [{"scope": "role"}, {"scope": "membership"}])
def test_assignment_create_requires_a_target(payload):
    with pytest.raises(ValidationError):
        AssignmentCreate.model_validate(payload)


@pytest.mark.parametrize(
    "activation",
    [
        {"schedules": [{"cron": "* * * *"}]},
        {"schedules": [{"cron": "* * * * *", "timezone": "Mars/Olympus"}]},
    ],
)
def test_schedule_triggers_are_validated(activation):
    with pytest.raises(ValidationError):
        _parse(activation=activation)


# ---------------------------------------------------------------------------
# Response, condition, and template helpers
# ---------------------------------------------------------------------------


def test_required_input_must_be_present_when_completing():
    with pytest.raises(HTTPException) as exc:
        _validate_responses(_step(), {}, completing=True)
    assert exc.value.status_code == 422
    _validate_responses(_step(), {}, completing=False)


def test_unknown_response_key_is_rejected():
    with pytest.raises(HTTPException):
        _validate_responses(_step(), {"other": 1}, completing=True)


@pytest.mark.parametrize("value", [-1, 11, "5", True])
def test_number_responses_are_typed_and_bounded(value):
    with pytest.raises(HTTPException):
        _validate_responses(_step(), {"n": value}, completing=True)


def test_check_requires_a_boolean():
    step = _step(inputs=[{"type": "check", "key": "c"}])
    with pytest.raises(HTTPException):
        _validate_responses(step, {"c": "yes"}, completing=True)
    _validate_responses(step, {"c": False}, completing=True)


def test_photo_max_items_is_enforced():
    step = _step(inputs=[{"type": "photo", "key": "p", "max_items": 1}])
    with pytest.raises(HTTPException):
        _validate_responses(step, {"p": ["a", "b"]}, completing=True)
    _validate_responses(step, {"p": "https://example.test/photo.jpg"}, completing=True)


def test_condition_operators():
    condition = StepCondition.model_validate(
        {"step_id": "s", "input_key": "n", "operator": "gte", "value": 5}
    )
    assert _condition_met(condition, {"s": {"n": 5}})
    assert not _condition_met(condition, {"s": {"n": 4}})
    assert not _condition_met(condition, {})
    contains = StepCondition.model_validate(
        {"step_id": "s", "input_key": "note", "operator": "contains", "value": "ok"}
    )
    assert _condition_met(contains, {"s": {"note": "all ok here"}})


def test_templates_render_typed_values():
    responses = {"walk-in": {"temperature": 38}}
    assert (
        _render("{{steps.walk-in.responses.temperature}}", responses) == 38
    )
    assert (
        _render("temp={{steps.walk-in.responses.temperature}}F", responses)
        == "temp=38F"
    )
    assert _render(
        {"t": "{{ steps.walk-in.responses.temperature }}"}, responses
    ) == {"t": 38}


def test_unknown_template_reference_fails():
    with pytest.raises(HTTPException):
        _render("{{steps.missing.responses.x}}", {})


@pytest.mark.parametrize(
    ("method", "path", "expected"),
    [
        ("GET", "/checklists", "checklists.root.read"),
        ("POST", "/checklists", "checklists.root.create"),
        ("GET", "/checklists/pending", "checklists.pending.read"),
        ("GET", "/checklists/runs/{run_id}", "checklists.runs.read"),
        (
            "POST",
            "/checklists/runs/{run_id}/steps/{step_id}/submit",
            "checklists.runs.steps.submit",
        ),
        ("POST", "/checklists/{checklist_id}/runs", "checklists.runs.create"),
        (
            "POST",
            "/checklists/{checklist_id}/assignments",
            "checklists.assignments.create",
        ),
        (
            "DELETE",
            "/checklists/{checklist_id}/assignments",
            "checklists.assignments.delete",
        ),
    ],
)
def test_checklist_routes_derive_permissions(method, path, expected):
    assert policy_for(method, path) == expected


# ---------------------------------------------------------------------------
# Schedule matching (no database)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("expression", "moment", "expected"),
    [
        ("0 8 * * *", datetime(2026, 1, 5, 8, 0), True),
        ("0 8 * * *", datetime(2026, 1, 5, 8, 1), False),
        ("*/15 * * * *", datetime(2026, 1, 5, 8, 45), True),
        ("*/15 * * * *", datetime(2026, 1, 5, 8, 44), False),
        ("10-20/5 * * * *", datetime(2026, 1, 5, 8, 10), True),
        ("10-20/5 * * * *", datetime(2026, 1, 5, 8, 15), True),
        ("10-20/5 * * * *", datetime(2026, 1, 5, 8, 12), False),
        ("0 9,18 * * 1-5", datetime(2026, 1, 5, 18, 0), True),  # Monday
        ("0 9 * * 0", datetime(2026, 1, 4, 9, 0), True),  # Sunday
        ("0 9 * * 0", datetime(2026, 1, 5, 9, 0), False),  # Monday
        ("30 6 1 7 *", datetime(2026, 7, 1, 6, 30), True),
        ("30 6 1 7 *", datetime(2026, 8, 1, 6, 30), False),
    ],
)
def test_cron_matches(expression, moment, expected):
    assert cron_matches(expression, moment) is expected


@pytest.mark.parametrize(
    "expression", ["* * * *", "60 * * * *", "* 24 * * *", "5-1 * * * *", "*/0 * * * *"]
)
def test_invalid_cron_is_rejected(expression):
    with pytest.raises(ValueError):
        cron_matches(expression, datetime(2026, 1, 5, 8, 0))


# ---------------------------------------------------------------------------
# Database-backed lifecycle (needs 019_checklists.sql applied)
# ---------------------------------------------------------------------------


async def _create_member(external_id: str) -> tuple[int, int, int]:
    connection = await asyncpg.connect(**database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        restaurant_id = await connection.fetchval(
            "INSERT INTO restaurants (name) VALUES ($1) RETURNING id",
            f"Checklist Test {uuid.uuid4().hex[:8]}",
        )
        user_id = await connection.fetchval(
            "INSERT INTO users (external_id, email) VALUES ($1, $2) RETURNING id",
            external_id,
            f"{external_id}@example.test",
        )
        membership_id = await connection.fetchval(
            "INSERT INTO restaurant_memberships (user_id, restaurant_id, role) "
            "VALUES ($1, $2, 'member') RETURNING id",
            user_id,
            restaurant_id,
        )
        return user_id, restaurant_id, membership_id
    finally:
        await connection.close()


async def _delete_member(user_id: int, restaurant_id: int) -> None:
    connection = await asyncpg.connect(**database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        await connection.execute("DELETE FROM audit_log WHERE user_id = $1", user_id)
        await connection.execute(
            "DELETE FROM audit_log WHERE restaurant_id = $1", restaurant_id
        )
        await connection.execute("DELETE FROM users WHERE id = $1", user_id)
        await connection.execute("DELETE FROM restaurants WHERE id = $1", restaurant_id)
    finally:
        await connection.close()


async def _grant_checklist_permissions(
    membership_id: int, restaurant_id: int, user_id: int
) -> None:
    keys = [key for key in permission_keys() if key.startswith("checklists.")]
    connection = await asyncpg.connect(**database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        await connection.execute(
            "INSERT INTO membership_permissions "
            "(restaurant_id, membership_id, permission_key, effect, granted_by) "
            "SELECT $1, $2, permission_key, 'allow', $3 "
            "FROM unnest($4::text[]) AS permission_key "
            "ON CONFLICT (membership_id, permission_key) DO NOTHING",
            restaurant_id,
            membership_id,
            user_id,
            keys,
        )
    finally:
        await connection.close()


def _headers(external_id: str, restaurant_id: int, secret: str) -> dict[str, str]:
    token = jwt.encode(
        {"sub": external_id, "exp": datetime.now(UTC) + timedelta(minutes=5)},
        secret,
        algorithm="HS256",
    )
    return {
        "Authorization": f"Bearer {token}",
        "X-Restaurant-ID": str(restaurant_id),
    }


def test_checklist_run_lifecycle_and_tenant_isolation(monkeypatch):
    external_id = f"checklist-test-{uuid.uuid4().hex}"
    other_external_id = f"{external_id}-other"
    secret = "checklist-test-secret-that-is-at-least-32-bytes"
    monkeypatch.setattr(app.state.settings, "auth_jwt_secret", secret)
    monkeypatch.setattr(app.state.settings, "auth_jwt_algorithm", "HS256")
    monkeypatch.setattr(app.state.settings, "auth_jwt_issuer", "")
    monkeypatch.setattr(app.state.settings, "auth_jwt_audience", "")

    async def scenario():
        user_id, restaurant_id, membership_id = await _create_member(external_id)
        other_user, other_restaurant, other_membership = await _create_member(
            other_external_id
        )
        try:
            await _grant_checklist_permissions(membership_id, restaurant_id, user_id)
            await _grant_checklist_permissions(
                other_membership, other_restaurant, other_user
            )
            headers = _headers(external_id, restaurant_id, secret)
            other_headers = _headers(other_external_id, other_restaurant, secret)
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                created = await client.post(
                    "/checklists",
                    headers=headers,
                    json={
                        "definition": _definition(
                            steps=[
                                {
                                    "id": "walk-in",
                                    "title": "Check the walk-in",
                                    "inputs": [
                                        {
                                            "type": "check",
                                            "key": "confirmed",
                                            "required": True,
                                        }
                                    ],
                                },
                                {
                                    "id": "log",
                                    "title": "Log context",
                                    "action": {
                                        "type": "endpoint",
                                        "method": "GET",
                                        "path": "/auth/context",
                                    },
                                },
                            ]
                        )
                    },
                )
                assert created.status_code == 201, created.text
                checklist_id = created.json()["id"]

                listing = await client.get("/checklists", headers=headers)
                assert listing.status_code == 200, listing.text
                assert [item["id"] for item in listing.json()] == [checklist_id]

                run = await client.post(
                    f"/checklists/{checklist_id}/runs", headers=headers, json={}
                )
                assert run.status_code == 201, run.text
                run_id = run.json()["id"]

                pending = await client.get("/checklists/pending", headers=headers)
                assert pending.status_code == 200, pending.text
                todo = next(item for item in pending.json() if item["run_id"] == run_id)
                assert todo["pending_steps"] == 2
                assert todo["next_step_id"] == "walk-in"

                first = await client.post(
                    f"/checklists/runs/{run_id}/steps/walk-in/submit",
                    headers=headers,
                    json={"responses": {"confirmed": True}},
                )
                assert first.status_code == 200, first.text

                second = await client.post(
                    f"/checklists/runs/{run_id}/steps/log/submit",
                    headers=headers,
                    json={},
                )
                assert second.status_code == 200, second.text
                assert second.json()["status"] == "completed"
                assert second.json()["steps"][1]["action_result"]["status_code"] == 200

                pending = await client.get("/checklists/pending", headers=headers)
                assert all(item["run_id"] != run_id for item in pending.json())

                hidden = await client.get(
                    f"/checklists/{checklist_id}", headers=other_headers
                )
                assert hidden.status_code == 404, hidden.text
        finally:
            await _delete_member(user_id, restaurant_id)
            await _delete_member(other_user, other_restaurant)

    asyncio.run(scenario())


async def _add_member(restaurant_id: int, external_id: str) -> tuple[int, int]:
    connection = await asyncpg.connect(**database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        user_id = await connection.fetchval(
            "INSERT INTO users (external_id, email) VALUES ($1, $2) RETURNING id",
            external_id,
            f"{external_id}@example.test",
        )
        membership_id = await connection.fetchval(
            "INSERT INTO restaurant_memberships (user_id, restaurant_id, role) "
            "VALUES ($1, $2, 'member') RETURNING id",
            user_id,
            restaurant_id,
        )
        return user_id, membership_id
    finally:
        await connection.close()


async def _delete_user(user_id: int) -> None:
    connection = await asyncpg.connect(**database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        await connection.execute("DELETE FROM audit_log WHERE user_id = $1", user_id)
        await connection.execute("DELETE FROM users WHERE id = $1", user_id)
    finally:
        await connection.close()


def _jwt_settings(monkeypatch, secret: str) -> None:
    monkeypatch.setattr(app.state.settings, "auth_jwt_secret", secret)
    monkeypatch.setattr(app.state.settings, "auth_jwt_algorithm", "HS256")
    monkeypatch.setattr(app.state.settings, "auth_jwt_issuer", "")
    monkeypatch.setattr(app.state.settings, "auth_jwt_audience", "")


def test_step_assignee_enforcement_claim_assign_and_cancel(monkeypatch):
    external_id = f"checklist-owner-{uuid.uuid4().hex}"
    peer_external_id = f"{external_id}-peer"
    outsider_external_id = f"{external_id}-outsider"
    secret = "checklist-test-secret-that-is-at-least-32-bytes"
    _jwt_settings(monkeypatch, secret)

    async def scenario():
        user_id, restaurant_id, membership_id = await _create_member(external_id)
        peer_user, peer_membership = await _add_member(restaurant_id, peer_external_id)
        outsider_user, outsider_restaurant, outsider_membership = await _create_member(
            outsider_external_id
        )
        try:
            await _grant_checklist_permissions(membership_id, restaurant_id, user_id)
            await _grant_checklist_permissions(peer_membership, restaurant_id, peer_user)
            await _grant_checklist_permissions(
                outsider_membership, outsider_restaurant, outsider_user
            )
            headers = _headers(external_id, restaurant_id, secret)
            peer_headers = _headers(peer_external_id, restaurant_id, secret)
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                created = await client.post(
                    "/checklists",
                    headers=headers,
                    json={
                        "definition": _definition(
                            steps=[
                                {"id": "one", "title": "One"},
                                {"id": "two", "title": "Two"},
                            ]
                        )
                    },
                )
                assert created.status_code == 201, created.text
                checklist_id = created.json()["id"]

                # The run is assigned to the peer's membership: only they may act.
                run = await client.post(
                    f"/checklists/{checklist_id}/runs",
                    headers=headers,
                    json={
                        "assignment": {
                            "scope": "membership",
                            "membership_id": peer_membership,
                        }
                    },
                )
                assert run.status_code == 201, run.text
                run_id = run.json()["id"]
                denied = await client.post(
                    f"/checklists/runs/{run_id}/steps/one/submit",
                    headers=headers,
                    json={},
                )
                assert denied.status_code == 403, denied.text
                allowed = await client.post(
                    f"/checklists/runs/{run_id}/steps/one/submit",
                    headers=peer_headers,
                    json={},
                )
                assert allowed.status_code == 200, allowed.text

                cancelled = await client.post(
                    f"/checklists/runs/{run_id}/cancel", headers=headers
                )
                assert cancelled.status_code == 200, cancelled.text
                assert cancelled.json()["status"] == "cancelled"
                after_cancel = await client.post(
                    f"/checklists/runs/{run_id}/steps/two/submit",
                    headers=peer_headers,
                    json={},
                )
                assert after_cancel.status_code == 409, after_cancel.text

                # A restaurant-scoped run lets anyone assign, but only the
                # assignee may claim and submit.
                run = await client.post(
                    f"/checklists/{checklist_id}/runs",
                    headers=headers,
                    json={"assignment": {"scope": "restaurant"}},
                )
                assert run.status_code == 201, run.text
                run_id = run.json()["id"]
                assigned = await client.post(
                    f"/checklists/runs/{run_id}/steps/two/assign",
                    headers=headers,
                    json={"scope": "membership", "membership_id": peer_membership},
                )
                assert assigned.status_code == 200, assigned.text
                not_yours = await client.post(
                    f"/checklists/runs/{run_id}/steps/two/claim", headers=headers
                )
                assert not_yours.status_code == 403, not_yours.text
                claimed = await client.post(
                    f"/checklists/runs/{run_id}/steps/two/claim", headers=peer_headers
                )
                assert claimed.status_code == 200, claimed.text
                step = next(
                    item for item in claimed.json()["steps"] if item["step_id"] == "two"
                )
                assert step["assignee_scope"] == "membership"
                assert step["assignee_membership_id"] == peer_membership

                # Targets from another tenant are rejected.
                cross = await client.post(
                    f"/checklists/runs/{run_id}/steps/one/assign",
                    headers=headers,
                    json={
                        "scope": "membership",
                        "membership_id": outsider_membership,
                    },
                )
                assert cross.status_code == 404, cross.text
        finally:
            await _delete_user(peer_user)
            await _delete_member(outsider_user, outsider_restaurant)
            await _delete_member(user_id, restaurant_id)

    asyncio.run(scenario())


def test_attachment_upload_download_and_tenant_isolation(monkeypatch):
    external_id = f"checklist-attach-{uuid.uuid4().hex}"
    other_external_id = f"{external_id}-other"
    secret = "checklist-test-secret-that-is-at-least-32-bytes"
    _jwt_settings(monkeypatch, secret)

    async def scenario():
        user_id, restaurant_id, membership_id = await _create_member(external_id)
        other_user, other_restaurant, other_membership = await _create_member(
            other_external_id
        )
        try:
            await _grant_checklist_permissions(membership_id, restaurant_id, user_id)
            await _grant_checklist_permissions(
                other_membership, other_restaurant, other_user
            )
            headers = _headers(external_id, restaurant_id, secret)
            other_headers = _headers(other_external_id, other_restaurant, secret)
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                content = b"\x89PNG\r\n\x1a\nphoto"
                uploaded = await client.post(
                    "/checklists/attachments",
                    headers=headers,
                    files={"file": ("photo.png", content, "image/png")},
                )
                assert uploaded.status_code == 201, uploaded.text
                body = uploaded.json()
                assert body["url"] == f"/checklists/attachments/{body['id']}"
                assert body["size"] == len(content)

                downloaded = await client.get(body["url"], headers=headers)
                assert downloaded.status_code == 200, downloaded.text
                assert downloaded.content == content
                assert downloaded.headers["content-type"] == "image/png"

                hidden = await client.get(body["url"], headers=other_headers)
                assert hidden.status_code == 404, hidden.text

                rejected = await client.post(
                    "/checklists/attachments",
                    headers=headers,
                    files={"file": ("notes.txt", b"hello", "text/plain")},
                )
                assert rejected.status_code == 415, rejected.text

                monkeypatch.setattr(service, "MAX_ATTACHMENT_BYTES", 4)
                too_big = await client.post(
                    "/checklists/attachments",
                    headers=headers,
                    files={"file": ("big.png", b"12345", "image/png")},
                )
                assert too_big.status_code == 413, too_big.text
        finally:
            await _delete_member(other_user, other_restaurant)
            await _delete_member(user_id, restaurant_id)

    asyncio.run(scenario())


def test_event_trigger_starts_matching_runs(monkeypatch):
    external_id = f"checklist-event-{uuid.uuid4().hex}"
    secret = "checklist-test-secret-that-is-at-least-32-bytes"
    _jwt_settings(monkeypatch, secret)

    async def scenario():
        user_id, restaurant_id, membership_id = await _create_member(external_id)
        try:
            await _grant_checklist_permissions(membership_id, restaurant_id, user_id)
            headers = _headers(external_id, restaurant_id, secret)
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                created = await client.post(
                    "/checklists",
                    headers=headers,
                    json={
                        "definition": _definition(
                            activation={
                                "events": [{"type": "equipment.breakdown"}]
                            }
                        )
                    },
                )
                assert created.status_code == 201, created.text
                unmatched = await client.post(
                    "/checklists",
                    headers=headers,
                    json={"definition": _definition(name="No events")},
                )
                assert unmatched.status_code == 201, unmatched.text

            async def trigger(event_type: str) -> list[int]:
                async with SessionLocal() as session:
                    await session.execute(
                        text(
                            "SELECT set_config('app.restaurant_id', :restaurant_id, true)"
                        ),
                        {"restaurant_id": str(restaurant_id)},
                    )
                    return await service.trigger_event_runs(
                        session, restaurant_id, event_type
                    )

            started = await trigger("equipment.breakdown")
            assert len(started) == 1
            assert await trigger("equipment.repair") == []

            connection = await asyncpg.connect(**database_settings())
            try:
                await connection.execute(
                    "SELECT set_config('app.bypass_rls', 'on', false)"
                )
                row = await connection.fetchrow(
                    "SELECT trigger_source, trigger_detail FROM checklist_runs "
                    "WHERE id = $1",
                    started[0],
                )
            finally:
                await connection.close()
            assert row["trigger_source"] == "event"
            assert json.loads(row["trigger_detail"])["type"] == "equipment.breakdown"
        finally:
            await _delete_member(user_id, restaurant_id)

    asyncio.run(scenario())


def test_schedule_worker_starts_one_run_per_occurrence(monkeypatch):
    external_id = f"checklist-schedule-{uuid.uuid4().hex}"
    secret = "checklist-test-secret-that-is-at-least-32-bytes"
    _jwt_settings(monkeypatch, secret)

    async def scenario():
        user_id, restaurant_id, membership_id = await _create_member(external_id)
        try:
            await _grant_checklist_permissions(membership_id, restaurant_id, user_id)
            headers = _headers(external_id, restaurant_id, secret)
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                created = await client.post(
                    "/checklists",
                    headers=headers,
                    json={
                        "definition": _definition(
                            activation={
                                "schedules": [
                                    {"cron": "* * * * *", "timezone": "UTC"}
                                ]
                            }
                        )
                    },
                )
                assert created.status_code == 201, created.text
                checklist_id = created.json()["id"]

            async with SessionLocal() as session:
                await session.execute(
                    text("SELECT set_config('app.bypass_rls', 'on', true)")
                )
                rows = (
                    await session.execute(
                        text(
                            "SELECT id, restaurant_id, version, definition "
                            "FROM checklist_definitions WHERE id = :checklist_id"
                        ),
                        {"checklist_id": checklist_id},
                    )
                ).all()
                await session.rollback()

            async def only_ours():
                return rows

            monkeypatch.setattr(scheduler, "_due_definitions", only_ours)
            assert await scheduler.run_due_schedules() == 1
            async with SessionLocal() as session:
                await session.execute(
                    text("SELECT set_config('app.bypass_rls', 'on', true)")
                )
                started_at = await session.scalar(
                    text(
                        "SELECT started_at FROM checklist_runs "
                        "WHERE definition_id = :checklist_id"
                    ),
                    {"checklist_id": checklist_id},
                )
                await session.rollback()
            assert await scheduler.run_due_schedules(started_at) == 0
        finally:
            await _delete_member(user_id, restaurant_id)

    asyncio.run(scenario())
