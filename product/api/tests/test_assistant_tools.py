from fastapi.testclient import TestClient

from app.main import app
from app.services.assistant.router import ChatStreamIn
from app.services.assistant import tools
from app.services.assistant.tool_registry import build_tools


def test_build_tools_exposes_every_registered_tool():
    definitions, registry = build_tools(app)

    assert len(definitions) == len(registry)
    assert definitions


def test_stream_chat_schema_accepts_optional_page_id():
    payload = ChatStreamIn(message="Show unpaid invoices", page_id="accounting")

    assert payload.page_id == "accounting"


def test_stream_route_ignores_page_scope(monkeypatch):
    client = TestClient(app)
    captured = {}

    async def stream_chat(message, session=None, provider=None, app=None):
        captured["message"] = message
        yield 'data: {"done":true}\n\ndata: [DONE]\n\n'

    monkeypatch.setattr(tools, "stream_chat", stream_chat)
    response = client.post(
        "/assistant/chat/stream",
        json={"message": "Show unpaid invoices", "page_id": "accounting"},
    )

    assert response.status_code == 200
    assert captured == {"message": "Show unpaid invoices"}

def test_stream_route_defaults_page_id_to_all(monkeypatch):
    captured = {}

    async def stream_chat(message, session=None, provider=None, app=None):
        captured["message"] = message
        yield 'data: {"done":true}\n\ndata: [DONE]\n\n'

    monkeypatch.setattr(tools, "stream_chat", stream_chat)
    client = TestClient(app)

    response = client.post("/assistant/chat/stream", json={"message": "hi"})

    assert response.status_code == 200
    assert captured == {"message": "hi"}
