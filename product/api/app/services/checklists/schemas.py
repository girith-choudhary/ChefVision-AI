"""Checklist definition (schema_version 1) and API request/response models.

The definition document is the shared contract in ``docs/checklist-workflow.md``.
Validation here is the server's half of it: the web client may render a draft,
but nothing is stored or executed until it validates.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SLUG_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,119}$"

AssignmentScope = Literal["restaurant", "role", "membership"]
InputType = Literal["check", "text", "number", "photo", "voice"]
ActionType = Literal["none", "task", "endpoint"]
ConditionOperator = Literal["eq", "neq", "gt", "gte", "lt", "lte", "contains"]
RunStatus = Literal["pending", "in_progress", "completed", "cancelled"]
StepStatus = Literal["pending", "in_progress", "completed", "skipped"]
TriggerSource = Literal["manual", "schedule", "event", "assignment"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


def is_relative_api_path(path: str) -> bool:
    """True when ``path`` is a relative path on this API, never another host."""

    if not path.startswith("/") or path.startswith("//"):
        return False
    if "://" in path or "\\" in path:
        return False
    parsed = urlsplit(path)
    return parsed.scheme == "" and parsed.netloc == ""


class AssignmentTarget(StrictModel):
    """Who a checklist or step is for.

    ``role_id``/``membership_id`` may be null in a template to mean
    "unresolved"; starting a run requires a concrete target.
    """

    scope: AssignmentScope = "restaurant"
    role_id: int | None = Field(default=None, ge=1)
    membership_id: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def validate_scope(self) -> AssignmentTarget:
        if self.scope == "restaurant" and (
            self.role_id is not None or self.membership_id is not None
        ):
            raise ValueError("restaurant assignments cannot name a role or membership")
        if self.scope == "role" and self.membership_id is not None:
            raise ValueError("role assignments cannot name a membership")
        if self.scope == "membership" and self.role_id is not None:
            raise ValueError("membership assignments cannot name a role")
        return self


class StepInput(StrictModel):
    type: InputType
    key: str = Field(pattern=SLUG_PATTERN)
    label: str = Field(default="", max_length=200)
    required: bool = False
    placeholder: str | None = Field(default=None, max_length=200)
    unit: str | None = Field(default=None, max_length=24)
    min: float | None = None
    max: float | None = None
    max_items: int | None = Field(default=None, ge=1, le=20)

    @model_validator(mode="after")
    def validate_type_fields(self) -> StepInput:
        if self.type == "number":
            if self.min is not None and self.max is not None and self.min > self.max:
                raise ValueError("min must be less than or equal to max")
        elif self.unit is not None or self.min is not None or self.max is not None:
            raise ValueError("unit, min, and max are only valid for number inputs")
        if self.type != "photo" and self.max_items is not None:
            raise ValueError("max_items is only valid for photo inputs")
        if self.type != "text" and self.placeholder is not None:
            raise ValueError("placeholder is only valid for text inputs")
        return self


class StepAction(StrictModel):
    type: ActionType = "none"
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"] | None = None
    path: str | None = Field(default=None, max_length=500)
    query: dict[str, Any] = Field(default_factory=dict)
    body: dict[str, Any] | None = None

    @model_validator(mode="after")
    def validate_endpoint(self) -> StepAction:
        if self.type == "endpoint":
            if self.method is None or not self.path:
                raise ValueError("endpoint actions require method and path")
            if not is_relative_api_path(self.path):
                raise ValueError("endpoint path must be a relative path on this API")
        elif (
            self.method is not None
            or self.path is not None
            or self.query
            or self.body is not None
        ):
            raise ValueError("only endpoint actions may set method, path, query, or body")
        return self


class StepCondition(StrictModel):
    step_id: str = Field(pattern=SLUG_PATTERN)
    input_key: str = Field(pattern=SLUG_PATTERN)
    operator: ConditionOperator
    value: Any = None


class ScheduleTrigger(StrictModel):
    cron: str = Field(min_length=1, max_length=120)
    timezone: str = Field(default="UTC", max_length=64)

    @field_validator("cron")
    @classmethod
    def validate_cron(cls, value: str) -> str:
        if len(value.split()) != 5:
            raise ValueError("cron must have five fields (minute hour day month weekday)")
        return value

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"unknown timezone: {value}") from exc
        return value


class EventTrigger(StrictModel):
    type: str = Field(min_length=1, max_length=120)
    equipment_id: int | None = Field(default=None, ge=1)


class Activation(StrictModel):
    manual: bool = True
    schedules: list[ScheduleTrigger] = Field(default_factory=list, max_length=20)
    events: list[EventTrigger] = Field(default_factory=list, max_length=20)


class ChecklistStep(StrictModel):
    id: str = Field(pattern=SLUG_PATTERN)
    title: str = Field(min_length=1, max_length=200)
    instructions: str = Field(default="", max_length=2000)
    inputs: list[StepInput] = Field(default_factory=list, max_length=30)
    action: StepAction = Field(default_factory=StepAction)
    assignee: AssignmentTarget | None = None
    depends_on: list[str] = Field(default_factory=list, max_length=30)
    condition: StepCondition | None = None

    @model_validator(mode="after")
    def validate_step(self) -> ChecklistStep:
        keys = [item.key for item in self.inputs]
        if len(keys) != len(set(keys)):
            raise ValueError(f"step '{self.id}' has duplicate input keys")
        if self.id in self.depends_on:
            raise ValueError(f"step '{self.id}' cannot depend on itself")
        if len(self.depends_on) != len(set(self.depends_on)):
            raise ValueError(f"step '{self.id}' has duplicate dependencies")
        return self


class ChecklistDefinitionDocument(StrictModel):
    schema_version: Literal[1]
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    assignment: AssignmentTarget = Field(default_factory=AssignmentTarget)
    activation: Activation = Field(default_factory=Activation)
    steps: list[ChecklistStep] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def validate_graph(self) -> ChecklistDefinitionDocument:
        ids = [step.id for step in self.steps]
        if len(ids) != len(set(ids)):
            raise ValueError("step ids must be unique")
        known = set(ids)
        for step in self.steps:
            missing = [dep for dep in step.depends_on if dep not in known]
            if missing:
                raise ValueError(
                    f"step '{step.id}' depends on unknown steps: {', '.join(missing)}"
                )
            if step.condition is not None and step.condition.step_id not in known:
                raise ValueError(
                    f"step '{step.id}' condition references unknown step "
                    f"'{step.condition.step_id}'"
                )
        _assert_acyclic(self.steps)
        return self


def _assert_acyclic(steps: list[ChecklistStep]) -> None:
    dependencies = {step.id: list(step.depends_on) for step in steps}
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(step_id: str) -> None:
        if step_id in visited:
            return
        if step_id in visiting:
            raise ValueError(f"depends_on contains a cycle at step '{step_id}'")
        visiting.add(step_id)
        for dependency in dependencies[step_id]:
            visit(dependency)
        visiting.remove(step_id)
        visited.add(step_id)

    for step_id in dependencies:
        visit(step_id)


class ChecklistCreate(StrictModel):
    definition: ChecklistDefinitionDocument
    active: bool = True


class ChecklistUpdate(StrictModel):
    definition: ChecklistDefinitionDocument | None = None
    active: bool | None = None


class AssignmentCreate(AssignmentTarget):
    """A concrete assignment row; scope targets are required."""

    @model_validator(mode="after")
    def validate_target(self) -> AssignmentCreate:
        if self.scope == "role" and self.role_id is None:
            raise ValueError("role assignments require role_id")
        if self.scope == "membership" and self.membership_id is None:
            raise ValueError("membership assignments require membership_id")
        return self


class AssignmentOut(BaseModel):
    id: int
    checklist_id: int
    scope: str
    role_id: int | None
    membership_id: int | None
    created_at: datetime


class ChecklistOut(BaseModel):
    id: int
    name: str
    description: str
    schema_version: int
    version: int
    active: bool
    definition: ChecklistDefinitionDocument
    assignments: list[AssignmentOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class RunCreate(StrictModel):
    assignment: AssignmentTarget | None = None
    trigger_source: TriggerSource = "manual"
    trigger_detail: dict[str, Any] = Field(default_factory=dict)


class StepSubmit(StrictModel):
    responses: dict[str, Any] = Field(default_factory=dict)
    status: Literal["in_progress", "completed", "skipped"] = "completed"


class StepRunOut(BaseModel):
    step_id: str
    position: int
    status: str
    assignee_scope: str | None = None
    assignee_role_id: int | None = None
    assignee_membership_id: int | None = None
    responses: dict[str, Any] = Field(default_factory=dict)
    action_result: dict[str, Any] | None = None
    completed_by: int | None = None
    completed_at: datetime | None = None


class RunOut(BaseModel):
    id: int
    checklist_id: int
    checklist_name: str | None = None
    definition_version: int
    definition_snapshot: ChecklistDefinitionDocument | None = None
    status: str
    assignment_scope: str
    assigned_role_id: int | None = None
    assigned_membership_id: int | None = None
    started_by: int | None = None
    trigger_source: str
    started_at: datetime
    completed_at: datetime | None = None
    steps: list[StepRunOut] = Field(default_factory=list)


class PendingTodoOut(BaseModel):
    run_id: int
    checklist_id: int
    name: str
    status: str
    assignment_scope: str
    assigned_role_id: int | None = None
    assigned_membership_id: int | None = None
    total_steps: int
    pending_steps: int
    next_step_id: str | None = None
    started_at: datetime


class AttachmentOut(BaseModel):
    id: int
    url: str
    content_type: str
    size: int
