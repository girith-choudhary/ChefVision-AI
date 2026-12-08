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


def test_invoice_html_table_extraction():
    from app.services.accounting.document_ingestion import extract_accounting_fields

    fields = extract_accounting_fields(
        "<b>SYSCO SAN FRANCISCO, INC.</b>"
        "<b>Invoice #: 482910472</b>"
        "<b>Invoice Date:</b> December 7, 2026"
        "<b>Due Date:</b> December 21, 2026"
        "<table><tr><th>Item #</th><th>Ord</th><th>Shp</th><th>Pack / Size</th>"
        "<th>Brand</th><th>Item Description</th><th>Unit Price</th><th>Ext. Price</th></tr>"
        "<tr><td><b>1048291</b></td><td>3</td><td>3</td><td>4 / 5 LB</td>"
        "<td>Sysco Classic</td><td>Chicken Breast, Boneless Skinless</td>"
        "<td>$58.40</td><td>$175.20</td></tr></table>"
        "<table><tr><td><b>TOTAL INVOICE AMOUNT DUE</b></td><td><b>$1,438.24</b></td></tr></table>"
    )
    assert fields["supplier"] == "SYSCO SAN FRANCISCO, INC."
    assert fields["invoice_number"] == "482910472"
    assert fields["invoice_date"].isoformat() == "2026-12-07"
    assert fields["due_date"].isoformat() == "2026-12-21"
    assert str(fields["total"]) == "1438.24"
    assert fields["lines"][0]["item_name"] == "Chicken Breast, Boneless Skinless"
    assert str(fields["lines"][0]["quantity"]) == "3"
    assert str(fields["lines"][0]["unit_cost"]) == "58.40"
