import asyncio

from app.main import app
from app.services.assistant import tools
from app.services.assistant.tool_registry import build_tools


def test_agent_trigger_is_available_to_assistant():
    definitions, registry = build_tools(app)
    names = {definition["name"] for definition in definitions}

    assert "create_agent_spec" in names
    assert "update_agent_spec" in names
    assert "list_background_agents" in names
    assert "trigger_background_agent" in names
    assert "list_agent_runs" in names
    assert "get_agent_run" in names
    assert "list_agent_schedules" in names
    assert "create_agent_schedule" in names
    assert registry["trigger_background_agent"]["path"] == "/agents/{agent_name}/trigger"


def test_all_registered_tools_are_exposed_without_page_scoping():
    definitions, registry = build_tools(app)
    names = {definition["name"] for definition in definitions}

    assert definitions
    assert {
        "list_background_agents",
        "trigger_background_agent",
        "list_agent_runs",
        "get_agent_run",
        "list_agent_schedules",
        "create_agent_schedule",
    }.issubset(names)


def test_greeting_does_not_call_agent_tools():
    definitions, _ = build_tools(app)
    selected = asyncio.run(
        tools.select_tools(
            tools.DEFAULT_PROVIDER,
            "Hi",
            definitions,
        )
    )

    assert selected == []
