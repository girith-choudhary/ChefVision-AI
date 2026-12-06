from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, raise_server_exceptions=False)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_inventory_items_endpoint_exists():
    # Without a reachable database the route answers 500 — it must exist.
    response = client.get("/inventory/stock-items")
    assert response.status_code in (200, 500)
