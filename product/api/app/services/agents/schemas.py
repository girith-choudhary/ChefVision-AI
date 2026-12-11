from datetime import time
from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, Field, field_validator


class AgentTriggerIn(BaseModel):
    restaurant_id: int | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class AgentEventIn(BaseModel):
    event_type: str = Field(min_length=1, max_length=180)
    restaurant_id: int | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class AgentScheduleIn(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    agent_name: str = Field(min_length=1, max_length=180)
    restaurant_id: int | None = None
    daily_at: time | None = None
    interval_seconds: int | None = Field(default=None, ge=15)
    payload: dict[str, Any] = Field(default_factory=dict)
    enabled: bool = True


class ChatTrigger(BaseModel):
    type: Literal["chat"] = "chat"


class ScheduleTrigger(BaseModel):
    type: Literal["schedule"] = "schedule"
    daily_at: time | None = None
    interval_seconds: int | None = Field(default=None, ge=15)


class EventTrigger(BaseModel):
    type: Literal["event"] = "event"
    event_type: str = Field(min_length=1, max_length=180)


AgentTrigger = Annotated[
    Union[ChatTrigger, ScheduleTrigger, EventTrigger], Field(discriminator="type")
]


class StepBase(BaseModel):
    output_key: str | None = None


class ToolCallStep(StepBase):
    type: Literal["tool.call"]
    tool: str
    args: dict[str, Any] = Field(default_factory=dict)


class LlmPromptStep(StepBase):
    type: Literal["llm.prompt"]
    instructions: str = Field(min_length=1)
    input_path: str | None = None
    output_schema: dict[str, Any] = Field(default_factory=dict)
    model: str | None = None


class TransformStep(StepBase):
    type: Literal["transform"]
    value: Any


class NotifyStep(StepBase):
    type: Literal["notify"]
    message: str
    channel: Literal["chat", "event"] = "chat"


class EmitEventStep(StepBase):
    type: Literal["emit.event"]
    event_type: str = Field(min_length=1, max_length=180)
    payload: dict[str, Any] = Field(default_factory=dict)


class OutputStep(StepBase):
    type: Literal["output"]
    value: Any = None


class ConditionStep(StepBase):
    type: Literal["condition"]
    left: Any
    operator: Literal["==", "!=", ">", ">=", "<", "<=", "contains", "truthy"]
    right: Any = None
    then: list[dict[str, Any]] = Field(default_factory=list)
    otherwise: list[dict[str, Any]] = Field(default_factory=list)


class ForeachStep(StepBase):
    type: Literal["foreach"]
    items_path: str
    item_name: str = "item"
    max_items: int = Field(default=100, ge=1, le=1000)
    steps: list[dict[str, Any]] = Field(default_factory=list)


AgentStep = Annotated[
    Union[
        ToolCallStep,
        LlmPromptStep,
        TransformStep,
        NotifyStep,
        EmitEventStep,
        OutputStep,
        ConditionStep,
        ForeachStep,
    ],
    Field(discriminator="type"),
]


class AgentSpec(BaseModel):
    version: Literal[1] = 1
    name: str = Field(min_length=3, max_length=180, pattern=r"^[a-z0-9][a-z0-9._-]*$")
    title: str = Field(min_length=1, max_length=180)
    description: str = ""
    status: Literal["active", "disabled"] = "active"
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    triggers: list[AgentTrigger] = Field(default_factory=list)
    steps: list[AgentStep] = Field(min_length=1)
    max_iterations: int = Field(default=1, ge=1, le=100)
    timeout_seconds: int = Field(default=600, ge=1, le=3600)

    @field_validator("input_schema", "output_schema")
    @classmethod
    def validate_json_schema(cls, value: dict[str, Any]) -> dict[str, Any]:
        if value and value.get("type") != "object":
            raise ValueError("Agent JSON schemas must have type=object")
        return value

    def event_types(self) -> list[str]:
        return [
            trigger.event_type
            for trigger in self.triggers
            if isinstance(trigger, EventTrigger)
        ]
