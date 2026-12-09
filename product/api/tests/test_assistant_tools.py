from fastapi.testclient import TestClient

from app.main import app
from app.services.assistant.router import ChatStreamIn
from app.services.assistant import tools
from app.services.assistant.tool_registry import build_tools


def test_build_tools_can_scope_by_page():
    all_definitions, all_registry = build_tools(app)
    accounting_definitions, accounting_registry = build_tools(app, page_id="accounting")

    assert len(all_definitions) == len(all_registry) > len(accounting_definitions)
    assert accounting_definitions
    assert accounting_registry
    assert all(tool_spec["path"].startswith("/accounting") for tool_spec in accounting_registry.values())


def test_build_tools_defaults_to_all_scope():
    all_definitions, _ = build_tools(app)
    explicit_all_definitions, _ = build_tools(app, page_id="all")

    assert all_definitions == explicit_all_definitions


def test_stream_chat_schema_accepts_optional_page_id():
    payload = ChatStreamIn(message="Show unpaid invoices", page_id="accounting")

    assert payload.page_id == "accounting"


def test_stream_chat_schema_rejects_unknown_page_id():
    client = TestClient(app)

    response = client.post(
        "/assistant/chat/stream",
        json={"message": "Show unpaid invoices", "page_id": "unknown"},
    )

    assert response.status_code == 422


def test_stream_route_passes_page_id_to_chat(monkeypatch):
    captured = {}

    async def stream_chat(message, session=None, provider=None, app=None, page_id=None):
        captured["message"] = message
        captured["page_id"] = page_id
        yield 'data: {"done":true}\n\ndata: [DONE]\n\n'

    monkeypatch.setattr(tools, "stream_chat", stream_chat)
    client = TestClient(app)

    response = client.post(
        "/assistant/chat/stream",
        json={"message": "Show unpaid invoices", "page_id": "accounting"},
    )

    assert response.status_code == 200
    assert captured == {"message": "Show unpaid invoices", "page_id": "accounting"}


def test_stream_route_defaults_page_id_to_all(monkeypatch):
    captured = {}

    async def stream_chat(message, session=None, provider=None, app=None, page_id=None):
        captured["page_id"] = page_id
        yield 'data: {"done":true}\n\ndata: [DONE]\n\n'

    monkeypatch.setattr(tools, "stream_chat", stream_chat)
    client = TestClient(app)

    response = client.post("/assistant/chat/stream", json={"message": "hi"})

    assert response.status_code == 200
    assert captured == {"page_id": "all"}
