import pytest
from pydantic import ValidationError

from app.services.agents.schemas import AgentSpec


def valid_spec() -> dict:
    return {
        "name": "system.health_check",
        "title": "System health check",
        "description": "Example runtime validation agent",
        "input_schema": {"type": "object"},
        "triggers": [{"type": "chat"}, {"type": "event", "event_type": "system.ping"}],
        "steps": [
            {"type": "transform", "value": "ok", "output_key": "status"},
            {"type": "output", "value": {"status": "$.steps.status"}},
        ],
    }


def test_agent_spec_validates_trigger_and_steps():
    spec = AgentSpec.model_validate(valid_spec())
    assert spec.event_types() == ["system.ping"]


def test_agent_spec_rejects_unknown_trigger_type():
    payload = valid_spec()
    payload["triggers"] = [{"type": "unknown"}]

    with pytest.raises(ValidationError):
        AgentSpec.model_validate(payload)


def test_agent_spec_rejects_unknown_step_type():
    payload = valid_spec()
    payload["steps"] = [{"type": "python.exec"}]

    with pytest.raises(ValidationError):
        AgentSpec.model_validate(payload)
