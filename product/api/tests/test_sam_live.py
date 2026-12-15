from fastapi.testclient import TestClient

from app.main import app


def test_sam_live_start_handshake():
    with TestClient(app) as client:
        with client.websocket_connect("/assistant/sam3/live") as websocket:
            ready = websocket.receive_json()
            assert ready["type"] == "ready"

            websocket.send_text('{"type":"start","prompt":"diagnostic"}')
            configured = websocket.receive_json()
            assert configured["type"] == "configured"
            assert configured["prompt"] == "diagnostic"
