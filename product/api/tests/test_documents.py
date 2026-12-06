from fastapi.testclient import TestClient

from app.main import app


def test_openapi_has_document_upload_endpoints():
    client = TestClient(app)
    paths = client.get("/openapi.json").json()["paths"]
    assert "/accounting/documents/upload" in paths
    assert "/assistant/upload" in paths


def test_invoice_text_extraction():
    from app.services.accounting.document_ingestion import extract_accounting_fields

    fields = extract_accounting_fields(
        "Supplier: Coastal Seafood\n"
        "Invoice number: INV-2043\n"
        "Invoice date: 2026-12-05\n"
        "Tax: 21.40\n"
        "item: Salmon fillet | qty: 10 | unit: lb | price: 12.50\n"
    )
    assert fields["supplier"] == "Coastal Seafood"
    assert fields["invoice_number"] == "INV-2043"
    assert fields["lines"][0]["item_name"] == "Salmon fillet"
    assert str(fields["lines"][0]["quantity"]) == "10"
