"""Checklist definitions, assignments, run state, and step execution.

A definition is a validated JSON document (see ``schemas``). Starting a run
copies the document into ``checklist_runs.definition_snapshot`` so later edits
never change an in-flight run.

Assignment resolution at run start prefers, in order: the request body, an
explicit ``checklist_assignments`` row (membership, then role, then
restaurant), and finally the ``assignment`` embedded in the definition.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.context import (
    RequestContext,
    current_request_context,
    current_request_headers,
)
from app.services.checklists.schemas import (
    AssignmentCreate,
    AssignmentTarget,
    ChecklistCreate,
    ChecklistDefinitionDocument,
    ChecklistStep,
    ChecklistUpdate,
    RunCreate,
    StepCondition,
    StepInput,
    StepSubmit,
    is_relative_api_path,
)

ACTIVE_RUN_STATUSES = ("pending", "in_progress")
CLOSED_STEP_STATUSES = ("completed", "skipped")
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024

_DEFINITION_COLUMNS = (
    "id, restaurant_id, name, description, schema_version, version, active, "
    "definition, created_by, created_at, updated_at"
)
_ASSIGNMENT_COLUMNS = (
    "id, definition_id AS checklist_id, scope, role_id, membership_id, created_at"
)
_RUN_SELECT = (
    "SELECT r.id, r.definition_id AS checklist_id, d.name AS checklist_name, "
    "r.definition_version, r.status, r.assignment_scope, r.assigned_role_id, "
    "r.assigned_membership_id, r.started_by, r.trigger_source, r.started_at, "
    "r.completed_at, r.definition_snapshot "
    "FROM checklist_runs r "
    "JOIN checklist_definitions d "
    "ON d.id = r.definition_id AND d.restaurant_id = r.restaurant_id "
)
_STEP_RUN_COLUMNS = (
    "step_id, position, status, assignee_scope, assignee_role_id, "
    "assignee_membership_id, responses, action_result, completed_by, completed_at"
)

_TEMPLATE = re.compile(
    r"\{\{\s*steps\.([A-Za-z0-9_-]+)\.responses\.([A-Za-z0-9_-]+)\s*\}\}"
)


def _json(value: Any) -> str:
    return json.dumps(value, default=str)


def _definition_out(row, assignments: list[dict] | None = None) -> dict:
    data = dict(row._mapping)
    data.pop("restaurant_id", None)
    data.pop("created_by", None)
    data["definition"] = ChecklistDefinitionDocument.model_validate(data["definition"])
    data["assignments"] = assignments or []
    return data


def _run_out(
    row, steps: list[dict] | None = None, include_snapshot: bool = False
) -> dict:
    data = dict(row._mapping)
    if include_snapshot:
        data["definition_snapshot"] = ChecklistDefinitionDocument.model_validate(
            data["definition_snapshot"]
        )
    else:
        data.pop("definition_snapshot", None)
    data["steps"] = steps or []
    return data


async def _definition_row(session: AsyncSession, restaurant_id: int, checklist_id: int):
    row = (
        await session.execute(
            text(
                f"SELECT {_DEFINITION_COLUMNS} FROM checklist_definitions "
                "WHERE id = :checklist_id AND restaurant_id = :restaurant_id"
            ),
            {"checklist_id": checklist_id, "restaurant_id": restaurant_id},
        )
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Checklist not found")
    return row


async def _run_row(session: AsyncSession, restaurant_id: int, run_id: int):
    row = (
        await session.execute(
            text(
                _RUN_SELECT
                + "WHERE r.id = :run_id AND r.restaurant_id = :restaurant_id"
            ),
            {"run_id": run_id, "restaurant_id": restaurant_id},
        )
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Checklist run not found")
    return row


async def _require_role(session: AsyncSession, restaurant_id: int, role_id: int) -> None:
    found = await session.scalar(
        text("SELECT 1 FROM roles WHERE id = :role_id AND restaurant_id = :restaurant_id"),
        {"role_id": role_id, "restaurant_id": restaurant_id},
    )
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")


async def _require_membership(
    session: AsyncSession, restaurant_id: int, membership_id: int
) -> None:
    found = await session.scalar(
        text(
            "SELECT 1 FROM restaurant_memberships "
            "WHERE id = :membership_id AND restaurant_id = :restaurant_id AND active = true"
        ),
        {"membership_id": membership_id, "restaurant_id": restaurant_id},
    )
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Membership not found")


async def _caller_membership(session: AsyncSession, context: RequestContext) -> int:
    membership_id = await session.scalar(
        text(
            "SELECT id FROM restaurant_memberships "
            "WHERE user_id = :user_id AND restaurant_id = :restaurant_id AND active = true"
        ),
        {"user_id": context.user_id, "restaurant_id": context.restaurant_id},
    )
    if membership_id is None:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "No active membership for this restaurant"
        )
    return membership_id


async def _caller_role_ids(session: AsyncSession, membership_id: int) -> set[int]:
    rows = (
        await session.execute(
            text("SELECT role_id FROM membership_roles WHERE membership_id = :membership_id"),
            {"membership_id": membership_id},
        )
    ).all()
    return {row.role_id for row in rows}


def _effective_assignee(step_run, run) -> tuple[str | None, int | None, int | None]:
    """A step assignee overrides the run assignment; otherwise the run applies."""

    if step_run.assignee_scope is not None:
        return (
            step_run.assignee_scope,
            step_run.assignee_role_id,
            step_run.assignee_membership_id,
        )
    return run.assignment_scope, run.assigned_role_id, run.assigned_membership_id


async def _enforce_assignee(
    session: AsyncSession,
    context: RequestContext,
    scope: str | None,
    role_id: int | None,
    membership_id: int | None,
) -> int:
    """Fail with 403 unless the caller may act on a step.

    ``restaurant`` (or no scope) allows any member, ``role`` requires one of the
    caller's roles, and ``membership`` requires the caller's own membership.
    Returns the caller's membership id.
    """

    caller_membership = await _caller_membership(session, context)
    if scope in (None, "restaurant"):
        return caller_membership
    if scope == "membership":
        if membership_id == caller_membership:
            return caller_membership
    elif scope == "role":
        if role_id in await _caller_role_ids(session, caller_membership):
            return caller_membership
    raise HTTPException(
        status.HTTP_403_FORBIDDEN, "This step is assigned to someone else"
    )


# ---------------------------------------------------------------------------
# Definitions
# ---------------------------------------------------------------------------


async def list_checklists(
    session: AsyncSession, restaurant_id: int, active: bool | None = None
) -> list[dict]:
    sql = (
        f"SELECT {_DEFINITION_COLUMNS} FROM checklist_definitions "
        "WHERE restaurant_id = :restaurant_id"
    )
    params: dict[str, Any] = {"restaurant_id": restaurant_id}
    if active is not None:
        sql += " AND active = :active"
        params["active"] = active
    sql += " ORDER BY name, id"
    rows = (await session.execute(text(sql), params)).all()
    return [_definition_out(row) for row in rows]


async def get_checklist(
    session: AsyncSession, restaurant_id: int, checklist_id: int
) -> dict:
    row = await _definition_row(session, restaurant_id, checklist_id)
    assignments = await list_assignments(session, restaurant_id, checklist_id)
    return _definition_out(row, assignments)


async def create_checklist(
    session: AsyncSession, context: RequestContext, payload: ChecklistCreate
) -> dict:
    document = payload.definition
    row = (
        await session.execute(
            text(
                "INSERT INTO checklist_definitions "
                "(restaurant_id, name, description, definition, schema_version, "
                "version, active, created_by) "
                "VALUES (:restaurant_id, :name, :description, CAST(:definition AS jsonb), "
                ":schema_version, 1, :active, :created_by) "
                f"RETURNING {_DEFINITION_COLUMNS}"
            ),
            {
                "restaurant_id": context.restaurant_id,
                "name": document.name,
                "description": document.description,
                "definition": _json(document.model_dump(mode="json")),
                "schema_version": document.schema_version,
                "active": payload.active,
                "created_by": context.user_id,
            },
        )
    ).first()
    await session.commit()
    return _definition_out(row)


async def update_checklist(
    session: AsyncSession,
    context: RequestContext,
    checklist_id: int,
    payload: ChecklistUpdate,
) -> dict:
    await _definition_row(session, context.restaurant_id, checklist_id)
    sets: list[str] = []
    params: dict[str, Any] = {
        "checklist_id": checklist_id,
        "restaurant_id": context.restaurant_id,
    }
    if payload.definition is not None:
        document = payload.definition
        sets.extend(
            [
                "name = :name",
                "description = :description",
                "definition = CAST(:definition AS jsonb)",
                "schema_version = :schema_version",
                "version = version + 1",
            ]
        )
        params.update(
            name=document.name,
            description=document.description,
            definition=_json(document.model_dump(mode="json")),
            schema_version=document.schema_version,
        )
    if payload.active is not None:
        sets.append("active = :active")
        params["active"] = payload.active
    if not sets:
        return await get_checklist(session, context.restaurant_id, checklist_id)

    sets.append("updated_at = now()")
    row = (
        await session.execute(
            text(
                f"UPDATE checklist_definitions SET {', '.join(sets)} "
                "WHERE id = :checklist_id AND restaurant_id = :restaurant_id "
                f"RETURNING {_DEFINITION_COLUMNS}"
            ),
            params,
        )
    ).first()
    await session.commit()
    return await get_checklist(session, context.restaurant_id, checklist_id)


async def delete_checklist(
    session: AsyncSession, restaurant_id: int, checklist_id: int
) -> None:
    deleted = (
        await session.execute(
            text(
                "DELETE FROM checklist_definitions "
                "WHERE id = :checklist_id AND restaurant_id = :restaurant_id "
                "RETURNING id"
            ),
            {"checklist_id": checklist_id, "restaurant_id": restaurant_id},
        )
    ).first()
    if deleted is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Checklist not found")
    await session.commit()


# ---------------------------------------------------------------------------
# Assignments
# ---------------------------------------------------------------------------


async def list_assignments(
    session: AsyncSession, restaurant_id: int, checklist_id: int
) -> list[dict]:
    rows = (
        await session.execute(
            text(
                f"SELECT {_ASSIGNMENT_COLUMNS} FROM checklist_assignments "
                "WHERE definition_id = :checklist_id AND restaurant_id = :restaurant_id "
                "ORDER BY id"
            ),
            {"checklist_id": checklist_id, "restaurant_id": restaurant_id},
        )
    ).all()
    return [dict(row._mapping) for row in rows]


# ---------------------------------------------------------------------------
# Attachments
# ---------------------------------------------------------------------------


async def create_attachment(
    session: AsyncSession,
    context: RequestContext,
    content_type: str | None,
    data: bytes,
) -> dict:
    if not content_type or not (
        content_type.startswith("image/") or content_type.startswith("audio/")
    ):
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "Attachments must be an image or audio file",
        )
    if not data:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "The attachment is empty"
        )
    if len(data) > MAX_ATTACHMENT_BYTES:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"Attachments are limited to {MAX_ATTACHMENT_BYTES} bytes",
        )
    row = (
        await session.execute(
            text(
                "INSERT INTO checklist_attachments "
                "(restaurant_id, content_type, size_bytes, file, uploaded_by) "
                "VALUES (:restaurant_id, :content_type, :size_bytes, :file, :uploaded_by) "
                "RETURNING id, content_type, size_bytes"
            ),
            {
                "restaurant_id": context.restaurant_id,
                "content_type": content_type,
                "size_bytes": len(data),
                "file": data,
                "uploaded_by": context.user_id,
            },
        )
    ).first()
    await session.commit()
    return {
        "id": row.id,
        "url": f"/checklists/attachments/{row.id}",
        "content_type": row.content_type,
        "size": row.size_bytes,
    }


async def get_attachment(
    session: AsyncSession, restaurant_id: int, attachment_id: int
) -> tuple[str, bytes]:
    row = (
        await session.execute(
            text(
                "SELECT content_type, file FROM checklist_attachments "
                "WHERE id = :attachment_id AND restaurant_id = :restaurant_id"
            ),
            {"attachment_id": attachment_id, "restaurant_id": restaurant_id},
        )
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Attachment not found")
    return row.content_type, bytes(row.file)


# ---------------------------------------------------------------------------
# Activation
# ---------------------------------------------------------------------------


async def trigger_event_runs(
    session: AsyncSession,
    restaurant_id: int,
    event_type: str,
    equipment_id: int | None = None,
    detail: dict | None = None,
) -> list[int]:
    """Start a run for every active checklist whose event triggers match."""

    detail = detail or {}
    rows = (
        await session.execute(
            text(
                "SELECT id, version, definition FROM checklist_definitions "
                "WHERE restaurant_id = :restaurant_id AND active = true "
                "AND jsonb_array_length("
                "COALESCE(definition->'activation'->'events', '[]'::jsonb)) > 0"
            ),
            {"restaurant_id": restaurant_id},
        )
    ).all()
    context = current_request_context()
    started: list[int] = []
    for row in rows:
        document = ChecklistDefinitionDocument.model_validate(row.definition)
        matching = [
            event
            for event in document.activation.events
            if event.type == event_type
            and (event.equipment_id is None or event.equipment_id == equipment_id)
        ]
        if not matching:
            continue
        scope, role_id, membership_id = await _resolve_run_assignment(
            session, restaurant_id, row.id, document, None
        )
        started.append(
            await _begin_run(
                session,
                restaurant_id,
                row.id,
                row.version,
                document,
                scope,
                role_id,
                membership_id,
                context.user_id if context is not None else None,
                "event",
                {"type": event_type, "equipment_id": equipment_id, **detail},
            )
        )
    if started:
        await session.commit()
    return started


async def start_definition_run(
    session: AsyncSession,
    restaurant_id: int,
    checklist_id: int,
    definition_version: int,
    document: ChecklistDefinitionDocument,
    started_by: int | None,
    trigger_source: str,
    trigger_detail: dict,
) -> int:
    """Resolve the assignment and start a run, then commit it."""

    scope, role_id, membership_id = await _resolve_run_assignment(
        session, restaurant_id, checklist_id, document, None
    )
    run_id = await _begin_run(
        session,
        restaurant_id,
        checklist_id,
        definition_version,
        document,
        scope,
        role_id,
        membership_id,
        started_by,
        trigger_source,
        trigger_detail,
    )
    await session.commit()
    return run_id


async def add_assignment(
    session: AsyncSession,
    context: RequestContext,
    checklist_id: int,
    payload: AssignmentCreate,
) -> dict:
    await _definition_row(session, context.restaurant_id, checklist_id)
    if payload.scope == "role":
        await _require_role(session, context.restaurant_id, payload.role_id)
    elif payload.scope == "membership":
        await _require_membership(session, context.restaurant_id, payload.membership_id)
    try:
        row = (
            await session.execute(
                text(
                    "INSERT INTO checklist_assignments "
                    "(restaurant_id, definition_id, scope, role_id, membership_id, created_by) "
                    "VALUES (:restaurant_id, :checklist_id, :scope, :role_id, :membership_id, "
                    ":created_by) "
                    f"RETURNING {_ASSIGNMENT_COLUMNS}"
                ),
                {
                    "restaurant_id": context.restaurant_id,
                    "checklist_id": checklist_id,
                    "scope": payload.scope,
                    "role_id": payload.role_id,
                    "membership_id": payload.membership_id,
                    "created_by": context.user_id,
                },
            )
        ).first()
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "That assignment already exists"
        ) from exc
    return dict(row._mapping)


async def delete_assignment(
    session: AsyncSession, restaurant_id: int, checklist_id: int, assignment_id: int
) -> None:
    deleted = (
        await session.execute(
            text(
                "DELETE FROM checklist_assignments "
                "WHERE id = :assignment_id AND definition_id = :checklist_id "
                "AND restaurant_id = :restaurant_id RETURNING id"
            ),
            {
                "assignment_id": assignment_id,
                "checklist_id": checklist_id,
                "restaurant_id": restaurant_id,
            },
        )
    ).first()
    if deleted is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Assignment not found")
    await session.commit()


# ---------------------------------------------------------------------------
# Runs
# ---------------------------------------------------------------------------


async def _resolve_run_assignment(
    session: AsyncSession,
    restaurant_id: int,
    checklist_id: int,
    document: ChecklistDefinitionDocument,
    requested: AssignmentTarget | None,
) -> tuple[str, int | None, int | None]:
    target = requested
    if target is None:
        row = (
            await session.execute(
                text(
                    "SELECT scope, role_id, membership_id FROM checklist_assignments "
                    "WHERE definition_id = :checklist_id AND restaurant_id = :restaurant_id "
                    "ORDER BY CASE scope "
                    "WHEN 'membership' THEN 0 WHEN 'role' THEN 1 ELSE 2 END, id LIMIT 1"
                ),
                {
                    "checklist_id": checklist_id,
                    "restaurant_id": restaurant_id,
                },
            )
        ).first()
        if row is not None:
            target = AssignmentTarget(
                scope=row.scope,
                role_id=row.role_id,
                membership_id=row.membership_id,
            )
        else:
            target = document.assignment

    if target.scope == "role":
        if target.role_id is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "Assign the checklist to a role before starting it",
            )
        await _require_role(session, restaurant_id, target.role_id)
    elif target.scope == "membership":
        if target.membership_id is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "Assign the checklist to a member before starting it",
            )
        await _require_membership(session, restaurant_id, target.membership_id)
    return target.scope, target.role_id, target.membership_id


async def _resolve_step_assignee(
    session: AsyncSession, restaurant_id: int, target: AssignmentTarget | None
) -> tuple[str | None, int | None, int | None]:
    if target is None:
        return None, None, None
    if target.scope == "role" and target.role_id is not None:
        await _require_role(session, restaurant_id, target.role_id)
        return "role", target.role_id, None
    if target.scope == "membership" and target.membership_id is not None:
        await _require_membership(session, restaurant_id, target.membership_id)
        return "membership", None, target.membership_id
    if target.scope == "restaurant":
        return "restaurant", None, None
    return None, None, None


async def _begin_run(
    session: AsyncSession,
    restaurant_id: int,
    checklist_id: int,
    definition_version: int,
    document: ChecklistDefinitionDocument,
    scope: str,
    role_id: int | None,
    membership_id: int | None,
    started_by: int | None,
    trigger_source: str,
    trigger_detail: dict,
) -> int:
    """Insert a run and its step rows; the caller commits."""

    run_id = (
        await session.execute(
            text(
                "INSERT INTO checklist_runs "
                "(restaurant_id, definition_id, definition_version, definition_snapshot, "
                "status, assignment_scope, assigned_role_id, assigned_membership_id, "
                "started_by, trigger_source, trigger_detail) "
                "VALUES (:restaurant_id, :definition_id, :definition_version, "
                "CAST(:definition_snapshot AS jsonb), 'pending', :assignment_scope, "
                ":assigned_role_id, :assigned_membership_id, :started_by, "
                ":trigger_source, CAST(:trigger_detail AS jsonb)) "
                "RETURNING id"
            ),
            {
                "restaurant_id": restaurant_id,
                "definition_id": checklist_id,
                "definition_version": definition_version,
                "definition_snapshot": _json(document.model_dump(mode="json")),
                "assignment_scope": scope,
                "assigned_role_id": role_id,
                "assigned_membership_id": membership_id,
                "started_by": started_by,
                "trigger_source": trigger_source,
                "trigger_detail": _json(trigger_detail),
            },
        )
    ).scalar_one()

    for position, step in enumerate(document.steps):
        assignee_scope, assignee_role_id, assignee_membership_id = (
            await _resolve_step_assignee(session, restaurant_id, step.assignee)
        )
        await session.execute(
            text(
                "INSERT INTO checklist_step_runs "
                "(restaurant_id, run_id, step_id, position, status, assignee_scope, "
                "assignee_role_id, assignee_membership_id) "
                "VALUES (:restaurant_id, :run_id, :step_id, :position, 'pending', "
                ":assignee_scope, :assignee_role_id, :assignee_membership_id)"
            ),
            {
                "restaurant_id": restaurant_id,
                "run_id": run_id,
                "step_id": step.id,
                "position": position,
                "assignee_scope": assignee_scope,
                "assignee_role_id": assignee_role_id,
                "assignee_membership_id": assignee_membership_id,
            },
        )
    return run_id


async def start_run(
    session: AsyncSession,
    context: RequestContext,
    checklist_id: int,
    payload: RunCreate,
) -> dict:
    definition = await _definition_row(session, context.restaurant_id, checklist_id)
    if not definition.active:
        raise HTTPException(status.HTTP_409_CONFLICT, "This checklist is inactive")
    document = ChecklistDefinitionDocument.model_validate(definition.definition)
    if payload.trigger_source == "manual" and not document.activation.manual:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This checklist does not allow manual start"
        )

    scope, role_id, membership_id = await _resolve_run_assignment(
        session, context.restaurant_id, checklist_id, document, payload.assignment
    )
    run_id = await _begin_run(
        session,
        context.restaurant_id,
        checklist_id,
        definition.version,
        document,
        scope,
        role_id,
        membership_id,
        context.user_id,
        payload.trigger_source,
        payload.trigger_detail,
    )
    await session.commit()
    return await get_run(session, context.restaurant_id, run_id)


async def list_runs(
    session: AsyncSession,
    restaurant_id: int,
    checklist_id: int | None = None,
    status_filter: str | None = None,
    limit: int = 50,
) -> list[dict]:
    sql = _RUN_SELECT + "WHERE r.restaurant_id = :restaurant_id"
    params: dict[str, Any] = {"restaurant_id": restaurant_id, "limit": limit}
    if checklist_id is not None:
        sql += " AND r.definition_id = :checklist_id"
        params["checklist_id"] = checklist_id
    if status_filter is not None:
        sql += " AND r.status = :status"
        params["status"] = status_filter
    sql += " ORDER BY r.started_at DESC, r.id DESC LIMIT :limit"
    rows = (await session.execute(text(sql), params)).all()
    return [_run_out(row) for row in rows]


async def get_run(session: AsyncSession, restaurant_id: int, run_id: int) -> dict:
    run = await _run_row(session, restaurant_id, run_id)
    steps = (
        await session.execute(
            text(
                f"SELECT {_STEP_RUN_COLUMNS} FROM checklist_step_runs "
                "WHERE run_id = :run_id ORDER BY position, id"
            ),
            {"run_id": run_id},
        )
    ).all()
    return _run_out(
        run, [dict(step._mapping) for step in steps], include_snapshot=True
    )


async def _assert_prerequisites(
    session: AsyncSession, run_id: int, step: ChecklistStep
) -> None:
    if not step.depends_on:
        return
    rows = (
        await session.execute(
            text(
                "SELECT step_id, status FROM checklist_step_runs "
                "WHERE run_id = :run_id AND step_id = ANY(CAST(:step_ids AS text[]))"
            ),
            {"run_id": run_id, "step_ids": step.depends_on},
        )
    ).all()
    done = {row.step_id for row in rows if row.status in CLOSED_STEP_STATUSES}
    missing = [step_id for step_id in step.depends_on if step_id not in done]
    if missing:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Complete the prerequisite steps first: " + ", ".join(missing),
        )


async def _responses_by_step(session: AsyncSession, run_id: int) -> dict[str, dict]:
    rows = (
        await session.execute(
            text("SELECT step_id, responses FROM checklist_step_runs WHERE run_id = :run_id"),
            {"run_id": run_id},
        )
    ).all()
    return {row.step_id: dict(row.responses or {}) for row in rows}


def _validate_responses(
    step: ChecklistStep, responses: Mapping[str, Any], completing: bool
) -> None:
    inputs = {item.key: item for item in step.inputs}
    unknown = sorted(set(responses) - set(inputs))
    if unknown:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Unknown input(s) for step '{step.id}': {', '.join(unknown)}",
        )
    for key, item in inputs.items():
        value = responses.get(key)
        missing = value is None or (isinstance(value, str) and not value.strip())
        if missing:
            if completing and item.required:
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_ENTITY,
                    f"Input '{key}' is required",
                )
            continue
        _validate_value(key, item, value)


def _validate_value(key: str, item: StepInput, value: Any) -> None:
    if item.type == "check":
        if not isinstance(value, bool):
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, f"Input '{key}' must be a boolean"
            )
    elif item.type in ("text", "voice"):
        if not isinstance(value, str):
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, f"Input '{key}' must be a string"
            )
    elif item.type == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, f"Input '{key}' must be a number"
            )
        if item.min is not None and value < item.min:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, f"Input '{key}' must be >= {item.min}"
            )
        if item.max is not None and value > item.max:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, f"Input '{key}' must be <= {item.max}"
            )
    elif item.type == "photo":
        urls = value if isinstance(value, list) else [value]
        if not urls or not all(isinstance(url, str) and url for url in urls):
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                f"Input '{key}' must be a URL or a list of URLs",
            )
        if item.max_items is not None and len(urls) > item.max_items:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                f"Input '{key}' allows at most {item.max_items} items",
            )


def _condition_met(condition: StepCondition, responses: Mapping[str, dict]) -> bool:
    value = responses.get(condition.step_id, {}).get(condition.input_key)
    if value is None:
        return False
    expected = condition.value
    operator = condition.operator
    if operator == "eq":
        return value == expected
    if operator == "neq":
        return value != expected
    if operator == "contains":
        try:
            return expected in value
        except TypeError:
            return False
    try:
        left, right = float(value), float(expected)
    except (TypeError, ValueError):
        return False
    if operator == "gt":
        return left > right
    if operator == "gte":
        return left >= right
    if operator == "lt":
        return left < right
    return left <= right  # lte


def _lookup_template(responses: Mapping[str, dict], step_id: str, key: str) -> Any:
    if step_id in responses and key in responses[step_id]:
        return responses[step_id][key]
    raise HTTPException(
        status.HTTP_422_UNPROCESSABLE_ENTITY,
        f"Unknown template reference steps.{step_id}.responses.{key}",
    )


def _render(value: Any, responses: Mapping[str, dict]) -> Any:
    if isinstance(value, str):
        whole = _TEMPLATE.fullmatch(value)
        if whole:
            return _lookup_template(responses, *whole.groups())
        return _TEMPLATE.sub(
            lambda match: str(_lookup_template(responses, *match.groups())), value
        )
    if isinstance(value, Mapping):
        return {key: _render(item, responses) for key, item in value.items()}
    if isinstance(value, list):
        return [_render(item, responses) for item in value]
    return value


async def _execute_action(
    app: FastAPI, action, responses: Mapping[str, dict]
) -> dict | None:
    if action.type == "none":
        return None
    if action.type == "task":
        return {"ok": True, "type": "task", "acknowledged": True}

    path = _render(action.path or "", responses)
    if not is_relative_api_path(path):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Endpoint action path must be relative to this API",
        )
    query = _render(action.query, responses)
    body = _render(action.body, responses) if action.body is not None else None
    headers = dict(current_request_headers() or {})

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://checklist.internal"
    ) as client:
        response = await client.request(
            action.method or "GET",
            path,
            params=query or None,
            json=body if body is not None else None,
            headers=headers,
        )
    try:
        payload = response.json()
    except ValueError:
        payload = response.text[:4000]
    return {"ok": response.is_success, "status_code": response.status_code, "body": payload}


async def _refresh_run_status(session: AsyncSession, run_id: int) -> None:
    counts = (
        await session.execute(
            text(
                "SELECT count(*) AS total, "
                "count(*) FILTER (WHERE status IN ('pending', 'in_progress')) AS open "
                "FROM checklist_step_runs WHERE run_id = :run_id"
            ),
            {"run_id": run_id},
        )
    ).one()
    if counts.total and counts.open == 0:
        await session.execute(
            text(
                "UPDATE checklist_runs SET status = 'completed', completed_at = now(), "
                "updated_at = now() WHERE id = :run_id AND status <> 'cancelled'"
            ),
            {"run_id": run_id},
        )
    else:
        await session.execute(
            text(
                "UPDATE checklist_runs SET status = 'in_progress', updated_at = now() "
                "WHERE id = :run_id AND status = 'pending'"
            ),
            {"run_id": run_id},
        )


async def submit_step(
    session: AsyncSession,
    context: RequestContext,
    app: FastAPI,
    run_id: int,
    step_id: str,
    payload: StepSubmit,
) -> dict:
    run = await _run_row(session, context.restaurant_id, run_id)
    if run.status not in ACTIVE_RUN_STATUSES:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"The run is already {run.status}"
        )
    step_run = (
        await session.execute(
            text(
                "SELECT id, status, assignee_scope, assignee_role_id, "
                "assignee_membership_id FROM checklist_step_runs "
                "WHERE run_id = :run_id AND step_id = :step_id "
                "AND restaurant_id = :restaurant_id"
            ),
            {
                "run_id": run_id,
                "step_id": step_id,
                "restaurant_id": context.restaurant_id,
            },
        )
    ).first()
    if step_run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Checklist step not found")
    if step_run.status in CLOSED_STEP_STATUSES:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"The step is already {step_run.status}"
        )
    await _enforce_assignee(session, context, *_effective_assignee(step_run, run))

    document = ChecklistDefinitionDocument.model_validate(run.definition_snapshot)
    step = next((item for item in document.steps if item.id == step_id), None)
    if step is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "The step is not part of this run"
        )
    if payload.status == "completed":
        await _assert_prerequisites(session, run_id, step)
    _validate_responses(step, payload.responses, completing=payload.status == "completed")

    responses = await _responses_by_step(session, run_id)
    responses[step_id] = payload.responses
    target_status = payload.status
    action_result: dict | None = None
    if target_status == "completed" and step.condition is not None:
        if not _condition_met(step.condition, responses):
            target_status = "skipped"
            action_result = {"skipped": True, "reason": "condition not met"}
    if target_status == "completed":
        action_result = await _execute_action(app, step.action, responses)
    elif target_status == "skipped":
        action_result = {"skipped": True, "reason": "submitted as skipped"}

    # A failed action keeps the step open so it can be retried, but its
    # responses and result are still stored.
    stored_status = target_status
    if action_result is not None and action_result.get("ok") is False:
        stored_status = "in_progress"

    await session.execute(
        text(
            "UPDATE checklist_step_runs SET status = :status, "
            "responses = CAST(:responses AS jsonb), "
            "action_result = CAST(:action_result AS jsonb), "
            "completed_by = :completed_by, "
            "completed_at = CASE WHEN :closed THEN now() ELSE completed_at END, "
            "updated_at = now() WHERE id = :step_run_id"
        ),
        {
            "status": stored_status,
            "responses": _json(payload.responses),
            "action_result": _json(action_result) if action_result is not None else None,
            "completed_by": context.user_id if stored_status in CLOSED_STEP_STATUSES else None,
            "closed": stored_status in CLOSED_STEP_STATUSES,
            "step_run_id": step_run.id,
        },
    )
    await _refresh_run_status(session, run_id)
    await session.commit()

    if action_result is not None and action_result.get("ok") is False:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            detail={
                "message": "The step action failed",
                "action_result": action_result,
            },
        )
    return await get_run(session, context.restaurant_id, run_id)


async def _step_run_row(
    session: AsyncSession, restaurant_id: int, run_id: int, step_id: str
):
    row = (
        await session.execute(
            text(
                "SELECT id, status, assignee_scope, assignee_role_id, "
                "assignee_membership_id FROM checklist_step_runs "
                "WHERE run_id = :run_id AND step_id = :step_id "
                "AND restaurant_id = :restaurant_id"
            ),
            {
                "run_id": run_id,
                "step_id": step_id,
                "restaurant_id": restaurant_id,
            },
        )
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Checklist step not found")
    return row


async def _active_run(session: AsyncSession, restaurant_id: int, run_id: int):
    run = await _run_row(session, restaurant_id, run_id)
    if run.status not in ACTIVE_RUN_STATUSES:
        raise HTTPException(status.HTTP_409_CONFLICT, f"The run is already {run.status}")
    return run


async def _set_step_assignee(
    session: AsyncSession,
    restaurant_id: int,
    run_id: int,
    step_run_id: int,
    scope: str,
    role_id: int | None,
    membership_id: int | None,
) -> dict:
    await session.execute(
        text(
            "UPDATE checklist_step_runs SET assignee_scope = :scope, "
            "assignee_role_id = :role_id, assignee_membership_id = :membership_id, "
            "updated_at = now() WHERE id = :step_run_id"
        ),
        {
            "scope": scope,
            "role_id": role_id,
            "membership_id": membership_id,
            "step_run_id": step_run_id,
        },
    )
    await session.commit()
    return await get_run(session, restaurant_id, run_id)


async def claim_step(
    session: AsyncSession, context: RequestContext, run_id: int, step_id: str
) -> dict:
    run = await _active_run(session, context.restaurant_id, run_id)
    step_run = await _step_run_row(session, context.restaurant_id, run_id, step_id)
    if step_run.status in CLOSED_STEP_STATUSES:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"The step is already {step_run.status}"
        )
    membership_id = await _enforce_assignee(
        session, context, *_effective_assignee(step_run, run)
    )
    return await _set_step_assignee(
        session,
        context.restaurant_id,
        run_id,
        step_run.id,
        "membership",
        None,
        membership_id,
    )


async def assign_step(
    session: AsyncSession,
    context: RequestContext,
    run_id: int,
    step_id: str,
    target: AssignmentTarget,
) -> dict:
    await _active_run(session, context.restaurant_id, run_id)
    step_run = await _step_run_row(session, context.restaurant_id, run_id, step_id)
    if step_run.status in CLOSED_STEP_STATUSES:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"The step is already {step_run.status}"
        )
    if target.scope == "role":
        if target.role_id is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, "role_id is required"
            )
        await _require_role(session, context.restaurant_id, target.role_id)
        scope, role_id, membership_id = "role", target.role_id, None
    elif target.scope == "membership":
        if target.membership_id is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, "membership_id is required"
            )
        await _require_membership(
            session, context.restaurant_id, target.membership_id
        )
        scope, role_id, membership_id = "membership", None, target.membership_id
    else:
        scope, role_id, membership_id = "restaurant", None, None
    return await _set_step_assignee(
        session,
        context.restaurant_id,
        run_id,
        step_run.id,
        scope,
        role_id,
        membership_id,
    )


async def cancel_run(session: AsyncSession, context: RequestContext, run_id: int) -> dict:
    await _active_run(session, context.restaurant_id, run_id)
    await session.execute(
        text(
            "UPDATE checklist_runs SET status = 'cancelled', completed_at = now(), "
            "updated_at = now() WHERE id = :run_id AND restaurant_id = :restaurant_id"
        ),
        {"run_id": run_id, "restaurant_id": context.restaurant_id},
    )
    await session.commit()
    return await get_run(session, context.restaurant_id, run_id)


async def list_pending(session: AsyncSession, context: RequestContext) -> list[dict]:
    membership_id = await _caller_membership(session, context)
    rows = (
        await session.execute(
            text(
                "WITH caller_roles AS ("
                "  SELECT role_id FROM membership_roles WHERE membership_id = :membership_id"
                ") "
                "SELECT r.id AS run_id, r.definition_id AS checklist_id, d.name, r.status, "
                "r.assignment_scope, r.assigned_role_id, r.assigned_membership_id, "
                "r.started_at, "
                "(SELECT count(*) FROM checklist_step_runs sr WHERE sr.run_id = r.id) "
                "  AS total_steps, "
                "(SELECT count(*) FROM checklist_step_runs sr "
                " WHERE sr.run_id = r.id AND sr.status IN ('pending', 'in_progress')) "
                "  AS pending_steps, "
                "(SELECT sr.step_id FROM checklist_step_runs sr "
                " WHERE sr.run_id = r.id AND sr.status IN ('pending', 'in_progress') "
                " ORDER BY sr.position, sr.id LIMIT 1) AS next_step_id "
                "FROM checklist_runs r "
                "JOIN checklist_definitions d "
                "ON d.id = r.definition_id AND d.restaurant_id = r.restaurant_id "
                "WHERE r.restaurant_id = :restaurant_id "
                "AND r.status IN ('pending', 'in_progress') "
                "AND ("
                "  r.assignment_scope = 'restaurant' "
                "  OR (r.assignment_scope = 'membership' "
                "      AND r.assigned_membership_id = :membership_id) "
                "  OR (r.assignment_scope = 'role' "
                "      AND r.assigned_role_id IN (SELECT role_id FROM caller_roles)) "
                "  OR EXISTS ("
                "    SELECT 1 FROM checklist_step_runs sr "
                "    WHERE sr.run_id = r.id AND sr.status IN ('pending', 'in_progress') "
                "    AND ("
                "      sr.assignee_scope = 'restaurant' "
                "      OR (sr.assignee_scope = 'membership' "
                "          AND sr.assignee_membership_id = :membership_id) "
                "      OR (sr.assignee_scope = 'role' "
                "          AND sr.assignee_role_id IN (SELECT role_id FROM caller_roles))"
                "    )"
                "  )"
                ") "
                "ORDER BY r.started_at, r.id"
            ),
            {
                "restaurant_id": context.restaurant_id,
                "membership_id": membership_id,
            },
        )
    ).all()
    return [dict(row._mapping) for row in rows]
