from fastapi.testclient import TestClient

from app.main import app
from tests.auth_support import auth_headers, ensure_test_identity


def test_sam_live_start_handshake():
    user_id = ensure_test_identity(3)
    with TestClient(app) as client:
        with client.websocket_connect(
            "/assistant/sam3/live", headers=auth_headers(user_id)
        ) as websocket:
            ready = websocket.receive_json()
            assert ready["type"] == "ready"

            websocket.send_text('{"type":"start","prompt":"diagnostic"}')
            configured = websocket.receive_json()
            assert configured["type"] == "configured"
            assert configured["prompt"] == "diagnostic"
