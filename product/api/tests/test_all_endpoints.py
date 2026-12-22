import json
import asyncio
import uuid
from datetime import datetime, timezone
from urllib.parse import unquote, urlparse
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch

import asyncpg
from fastapi.testclient import TestClient

from app.main import app
from app.services.llm.kernel import service as kernel_service
from app.services.llm.kernel.service import STAGE_FILES
from tests.auth_support import auth_headers, ensure_test_identity


def database_settings():
    parsed = urlparse(
        app.state.settings.admin_database_url.replace("postgresql+asyncpg", "postgresql")
    )
    return {
        "host": parsed.hostname,
        "port": parsed.port,
        "user": parsed.username,
        "password": unquote(parsed.password or ""),
        "database": parsed.path.lstrip("/"),
    }


REQUEST_HEADERS: dict[str, str] = {}


def _without_server_owned_tenant(value):
    if isinstance(value, dict):
        return {
            key: _without_server_owned_tenant(item)
            for key, item in value.items()
            if key != "restaurant_id"
        }
    if isinstance(value, list):
        return [_without_server_owned_tenant(item) for item in value]
    return value


def request(client, method, path, *, params=None, json=None, files=None):
    response = client.request(
        method,
        path,
        params=params,
        json=_without_server_owned_tenant(json),
        files=files,
        headers=REQUEST_HEADERS,
    )
    assert response.status_code < 500, f"{method} {path}: {response.status_code} {response.text}"
    return response


def create(client, path, payload):
    response = request(client, "POST", path, json=payload)
    assert response.status_code in {200, 201}, response.text
    return response.json()


def ensure_restaurant():
    async def read_or_create_restaurant():
        connection = await asyncpg.connect(**database_settings())
        try:
            await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
            restaurant_id = await connection.fetchval("SELECT id FROM restaurants LIMIT 1")
            if restaurant_id is None:
                restaurant_id = await connection.fetchval(
                    "INSERT INTO restaurants (name) VALUES ($1) RETURNING id",
                    "Endpoint matrix restaurant",
                )
            return restaurant_id
        finally:
            await connection.close()

    return asyncio.run(read_or_create_restaurant())


async def _primary_keys(connection):
    rows = await connection.fetch(
        "SELECT c.relname, a.attname AS key_name, "
        "pg_catalog.format_type(a.atttypid, a.atttypmod) AS key_type "
        "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "JOIN pg_index i ON i.indrelid = c.oid AND i.indisprimary "
        "JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum = i.indkey[0] "
        "WHERE n.nspname = 'public' AND c.relkind = 'r' AND i.indnatts = 1"
    )
    return (
        {row["relname"]: row["key_name"] for row in rows},
        {row["relname"]: row["key_type"] for row in rows},
    )


async def snapshot_database():
    connection = await asyncpg.connect(**database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        tables = [
            row["relname"] for row in await connection.fetch(
                "SELECT relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname = 'public' AND c.relkind = 'r' ORDER BY relname"
            )
        ]
        key_columns, _ = await _primary_keys(connection)
        snapshot = {}
        for table in tables:
            key = key_columns.get(table)
            if key is None:
                continue
            rows = await connection.fetch(f'SELECT * FROM public."{table}"')
            snapshot[table] = {row[key]: dict(row) for row in rows}
        return snapshot
    finally:
        await connection.close()


async def restore_database(snapshot):
    connection = await asyncpg.connect(**database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        async with connection.transaction():
            trigger_tables = [
                row["table_name"] for row in await connection.fetch(
                    "SELECT DISTINCT tgrelid::regclass::text AS table_name "
                    "FROM pg_trigger WHERE NOT tgisinternal"
                )
            ]
            for table in trigger_tables:
                await connection.execute(f'ALTER TABLE public."{table}" DISABLE TRIGGER USER')

            foreign_children = {
                row["child"]: set()
                for row in await connection.fetch(
                    "SELECT c.relname AS child FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = 'public' AND c.relkind = 'r'"
                )
            }
            for row in await connection.fetch(
                "SELECT child.relname AS child, parent.relname AS parent FROM pg_constraint con "
                "JOIN pg_class child ON child.oid = con.conrelid "
                "JOIN pg_class parent ON parent.oid = con.confrelid "
                "JOIN pg_namespace n ON n.oid = child.relnamespace "
                "WHERE con.contype = 'f' AND n.nspname = 'public' AND child.relname <> parent.relname"
            ):
                foreign_children[row["parent"]].add(row["child"])

            key_columns, key_types = await _primary_keys(connection)

            deletion_order = []
            remaining = set(snapshot)
            while remaining:
                ready = sorted(
                    table for table in remaining
                    if not foreign_children.get(table, set()) & remaining
                )
                if not ready:
                    ready = sorted(remaining)
                for table in ready:
                    deletion_order.append(table)
                    remaining.remove(table)

            for table in deletion_order:
                key = key_columns[table]
                before = snapshot[table]
                current_rows = await connection.fetch(f'SELECT * FROM public."{table}"')
                current = {row[key]: dict(row) for row in current_rows}
                new_ids = [row_id for row_id in current if row_id not in before]
                if new_ids:
                    await connection.execute(
                        f'DELETE FROM public."{table}" WHERE "{key}" = ANY($1::{key_types[table]}[])',
                        new_ids,
                    )
                for row_id, original in before.items():
                    if row_id in current and current[row_id] != original:
                        columns = [column for column in original if column != key]
                        assignments = ", ".join(
                            f"{column} = ${index + 2}" for index, column in enumerate(columns)
                        )
                        values = [row_id, *(original[column] for column in columns)]
                        await connection.execute(
                            f'UPDATE public."{table}" SET {assignments} WHERE "{key}" = $1', *values
                        )

            audit_rows = await connection.fetch("SELECT id FROM audit_log")
            new_audit_ids = [row["id"] for row in audit_rows if row["id"] not in snapshot["audit_log"]]
            if new_audit_ids:
                await connection.execute(
                    "DELETE FROM audit_log WHERE id = ANY($1::bigint[])", new_audit_ids
                )

            for table in trigger_tables:
                await connection.execute(f'ALTER TABLE public."{table}" ENABLE TRIGGER USER')
    finally:
        await connection.close()


def comparable_snapshot(snapshot):
    """Compare business state while excluding append-only audit history and trigger-managed timestamps."""

    return {
        table: {
            row_id: {
                column: value
                for column, value in row.items()
                if column != "updated_at"
            }
            for row_id, row in rows.items()
        }
        for table, rows in snapshot.items()
        if table != "audit_log"
    }


def test_all_service_endpoints_use_the_database_without_500s():
    snapshot = asyncio.run(snapshot_database())
    try:
        with TestClient(app) as client:
            with TemporaryDirectory() as kernel_directory:
                kernel_directory = Path(kernel_directory)
                for filename in STAGE_FILES:
                    (kernel_directory / filename).write_text("# endpoint matrix\n", encoding="utf-8")
                kernel_service.KERNEL_DIR = kernel_directory

                async def fake_stream_chat(*args, **kwargs):
                    yield 'data: {"done":true}\n\ndata: [DONE]\n\n'

                with (
                    patch(
                        "app.services.assistant.router.tools.chat",
                        new=AsyncMock(return_value={"message": "matrix"}),
                    ),
                    patch(
                        "app.services.assistant.router.tools.stream_chat",
                        new=fake_stream_chat,
                    ),
                    patch(
                        "app.services.forecasting.router.service.operational_performance_answer",
                        new=AsyncMock(return_value={}),
                    ),
                    patch(
                        "app.services.forecasting.router.service.cost_performance_answer",
                        new=AsyncMock(return_value={}),
                    ),
                    patch(
                        "app.services.menu.service.process_menu",
                        new=AsyncMock(return_value={"menu": {}, "recipes": []}),
                    ),
                ):
                    run_endpoint_matrix(client)
    finally:
        asyncio.run(restore_database(snapshot))
    assert comparable_snapshot(asyncio.run(snapshot_database())) == comparable_snapshot(snapshot)


def run_endpoint_matrix(client):
        restaurant_id = ensure_restaurant()
        user_id = ensure_test_identity(restaurant_id)
        REQUEST_HEADERS.clear()
        REQUEST_HEADERS.update(auth_headers(user_id))
        assert client.get("/health").status_code == 200
        unique = f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"

        inventory_item = create(client, "/inventory/stock-items", {
            "name": f"Endpoint Matrix Ingredient {unique}", "restaurant_id": restaurant_id,
            "quantity": 10, "unit": "ea", "unit_cost": 2, "par_level": 12,
        })
        item = create(client, "/menu/ingredients", {
            "name": f"Endpoint Matrix Item {unique}", "base_unit": "ea",
        })
        recipe = create(client, "/menu/recipes", {
            "restaurant_id": restaurant_id, "name": f"Endpoint Matrix Recipe {unique}", "price": 10,
        })
        create(client, f"/menu/recipes/{recipe['id']}/ingredients", {
            "item_id": item["id"], "quantity": 1,
        })
        supplier = create(client, "/accounting/suppliers", {
            "restaurant_id": restaurant_id, "name": f"Endpoint Matrix Supplier {unique}",
        })
        order = create(client, "/accounting/purchase-orders", {
            "restaurant_id": restaurant_id, "supplier_id": supplier["id"], "order_number": f"MATRIX-PO-{unique}",
            "lines": [{"item_id": item["id"], "quantity_ordered": 1, "ordered_unit_cost": 2}],
        })
        invoice = create(client, "/accounting/invoices", {
            "restaurant_id": restaurant_id, "supplier_id": supplier["id"], "invoice_number": f"MATRIX-INV-{unique}",
            "invoice_date": "2026-12-07",
            "lines": [{"item_id": item["id"], "quantity": 1, "unit_cost": 2}],
        })
        invoice_id = invoice["invoice"]["id"]
        template = create(client, "/inventory/checklist/templates", {
            "name": f"Endpoint Matrix Checklist {unique}", "restaurant_id": restaurant_id,
            "items": [{"title": "Temperature checked"}],
        })
        run = create(client, "/inventory/checklist/runs", {
            "template_id": template["id"], "restaurant_id": restaurant_id,
        })
        create(client, "/inventory/checklist/results", {
            "checklist_run_id": run["id"], "template_item_id": template["items"][0]["id"],
            "passed": True, "completed_by": "Endpoint matrix",
        })
        request(client, "POST", f"/inventory/checklist/runs/{run['id']}/close")
        action = create(client, "/inventory/corrective-actions", {
            "checklist_run_id": run["id"], "title": f"Fix finding {unique}",
        })
        count = create(client, "/inventory/counts", {
            "sheet_name": f"Endpoint Matrix Count {unique}", "restaurant_id": restaurant_id,
            "created_by": "Endpoint matrix",
            "lines": [{"inventory_item_id": inventory_item["id"], "counted_quantity": 9}],
        })
        request(client, "POST", f"/inventory/counts/{count['id']}/submit", json={
            "counted_by": "Endpoint matrix",
            "lines": [{"inventory_item_id": inventory_item["id"], "counted_quantity": 9}],
        })
        equipment = create(client, "/inventory/equipment", {
            "name": f"Endpoint Matrix Equipment {unique}", "restaurant_id": restaurant_id,
        })
        work_order = create(client, "/inventory/equipment/work-orders", {
            "equipment_id": equipment["id"], "issue": "Matrix verification issue",
        })
        create(client, "/inventory/equipment/contracts", {
            "equipment_id": equipment["id"], "provider": "Matrix service",
        })
        create(client, "/inventory/equipment/temperature-logs", {
            "equipment_id": equipment["id"], "temperature": 4,
        })
        create(client, "/inventory/equipment/maintenance-schedules", {
            "equipment_id": equipment["id"], "title": "Matrix maintenance",
        })
        create(client, "/inventory/equipment/breakdowns", {
            "equipment_id": equipment["id"], "issue": "Matrix breakdown",
        })
        request(client, "PATCH", f"/inventory/equipment/work-orders/{work_order['id']}", json={"status": "in_progress"})
        request(client, "POST", f"/inventory/equipment/work-orders/{work_order['id']}/escalate")

        ids = {
            "action_id": action["id"], "announcement_id": 1, "count_id": count["id"],
                "equipment_id": equipment["id"], "invoice_id": invoice_id,
            "item_id": item["id"], "order_id": order["purchase_order"]["id"],
            "recipe_id": recipe["id"], "run_id": run["id"],
            "supplier_id": supplier["id"], "template_id": template["id"],
            "work_order_id": work_order["id"],
        }
        query_values = {
            "restaurant_id": restaurant_id, "start_date": "2026-12-01", "end_date": "2026-12-07",
            "business_date": "2026-12-06", "period_start": "2026-12-01",
            "period_end": "2026-12-07", "closed_by": "Endpoint matrix",
        }
        tested = set()

        spec = client.get("/openapi.json").json()
        for path, methods in spec["paths"].items():
            for method, operation in methods.items():
                if method not in {"get", "post", "put", "patch", "delete"}:
                    continue
                tested.add(operation["operationId"])
                filled_path = path
                query_parameters = {}
                for parameter in operation.get("parameters", []):
                    if parameter["in"] == "path":
                        value = ids.get(parameter["name"], {
                            "filename": next(iter(STAGE_FILES)),
                            "table_name": "restaurants",
                            "trace_id": "00000000-0000-0000-0000-000000000000",
                        }.get(parameter["name"], 1))
                        filled_path = filled_path.replace("{" + parameter["name"] + "}", str(value))
                    elif method == "get" and parameter.get("required"):
                        query_parameters[parameter["name"]] = query_values.get(parameter["name"], 1)
                if method == "get":
                    request(client, "GET", filled_path, params=query_parameters)

        mutations = {
            ("POST", "/accounting/accounting-categories"): {
                "restaurant_id": restaurant_id, "name": f"Matrix category {unique}",
            },
            ("POST", "/accounting/bill-payments"): {
                "restaurant_id": restaurant_id, "invoice_id": invoice_id, "amount": 1,
            },
            ("POST", "/accounting/invoices/upload"): None,
            ("POST", "/accounting/documents/upload"): None,
            ("POST", "/accounting/invoices/extract"): None,
            ("POST", f"/accounting/invoices/{invoice_id}/export"): {"target": "quickbooks"},
            ("POST", "/accounting/labor/import"): {
                "restaurant_id": restaurant_id, "source": "matrix", "period_start": "2026-12-01",
                "period_end": "2026-12-07",
            },
            ("POST", f"/accounting/purchase-orders/{order['purchase_order']['id']}/export"): {"target": "vendor"},
            ("PATCH", f"/accounting/suppliers/{supplier['id']}"): {"email": "matrix@example.com"},
            ("POST", "/accounting/vendor-mappings"): {
                "restaurant_id": restaurant_id, "item_id": item["id"], "supplier_id": supplier["id"],
            },
            ("POST", "/assistant/chat"): {"message": ""},
            ("POST", "/assistant/chat/stream"): {"message": ""},
            ("POST", "/assistant/upload"): None,
            ("POST", "/data/engine/chat/access"): {"channel": "matrix", "message": "test"},
            ("POST", "/data/engine/imports/labor"): {
                "employee_id": 1, "event_type": "clock_in",
                "event_at": "2026-12-06T08:00:00Z", "source": "matrix",
            },
            ("POST", "/data/engine/imports/pmix"): [{
                "restaurant_id": restaurant_id, "receipt_number": f"MATRIX-PMIX-{unique}",
                "business_date": "2026-12-06",
                "items": [{"recipe_id": recipe["id"], "quantity": 1, "gross_price": 10, "net_price": 10}],
            }],
            ("POST", "/data/engine/imports/pos"): [{
                "restaurant_id": restaurant_id, "receipt_number": f"MATRIX-POS-{unique}",
                "business_date": "2026-12-06",
                "items": [{"recipe_id": recipe["id"], "quantity": 1, "gross_price": 10, "net_price": 10}],
            }],
            ("POST", "/data/engine/orders"): {
                "restaurant_id": restaurant_id, "supplier_id": supplier["id"], "order_number": f"MATRIX-VENDOR-{unique}",
                "status": "draft", "order_date": "2026-12-07",
                "lines": [{"item_id": item["id"], "quantity_ordered": 1, "ordered_unit_cost": 2, "currency": "USD"}],
            },
            ("POST", f"/data/engine/accounting/invoices/{invoice_id}/transfer"): None,
            ("POST", "/forecasting/ai/cost-financial-performance"): {"question": ""},
            ("POST", "/forecasting/ai/operational-performance"): {"question": ""},
            ("POST", "/forecasting/pos-sales/import"): [{
                "restaurant_id": restaurant_id, "receipt_number": f"MATRIX-FORECAST-{unique}",
                "business_date": "2026-12-06",
                "items": [{"recipe_id": recipe["id"], "quantity": 1, "gross_price": 10, "net_price": 10}],
            }],
            ("POST", "/forecasting/pmix/import"): [{
                "restaurant_id": restaurant_id, "receipt_number": f"MATRIX-PMIX2-{unique}",
                "business_date": "2026-12-06",
                "items": [{"recipe_id": recipe["id"], "quantity": 1, "gross_price": 10, "net_price": 10}],
            }],
            ("POST", "/inventory/usage/comparison"): {
                "period_start": "2026-12-01", "period_end": "2026-12-07",
                "theoretical_lines": [{"inventory_item_id": inventory_item["id"], "theoretical_quantity": 1}],
            },
            ("POST", "/llm/decision/images/classify"): None,
            ("POST", "/menu/ai/costing"): {
                "recipe_id": recipe["id"], "target_food_cost_percent": 30,
            },
            ("POST", "/menu/cost/price-impact"): {
                "item_id": item["id"], "price_change_percent": 5,
            },
            ("POST", "/menu/cost/purchase-lines"): {
                    "invoice_id": invoice_id, "item_id": item["id"], "quantity": 1, "unit_cost": 3,
            },
            ("POST", "/menu/uploads"): None,
            ("POST", "/timesheet/announcements"): {
                "title": f"Matrix {unique}", "body": "Matrix announcement", "created_by": "Endpoint matrix",
            },
            ("POST", "/timesheet/setup"): {"open_time": "08:00", "close_time": "16:00"},
            ("POST", "/timesheet/weeks/2026-12-07"): None,
            ("POST", "/timesheet/shifts/1/assignment"): {"employee_id": 1},
            ("DELETE", "/timesheet/shifts/1/assignment"): None,
            ("PUT", f"/llm/kernel/files/{next(iter(STAGE_FILES))}"): {"code": "# endpoint matrix\n"},
            ("POST", "/onboarding/interactions"): {
                "step": "goals", "responses": {"goals": ["endpoint matrix"]},
            },
        }

        for (method, path), payload in mutations.items():
            operation = spec["paths"].get(path, {}).get(method.lower(), {})
            if not operation:
                continue
            tested.add(operation["operationId"])
            filled_path = path
            for name, value in ids.items():
                filled_path = filled_path.replace("{" + name + "}", str(value))
            if payload is None:
                if path == "/menu/uploads":
                    files = [("files", ("matrix.png", b"menu", "image/png"))]
                elif "upload" in path:
                    files = {"file": ("matrix.txt", b"", "text/plain")}
                else:
                    files = {"files": ("matrix.png", b"", "image/png")}
                request(client, method, filled_path, files=files)
            else:
                request(client, method, filled_path, json=payload)

        expected = {
            (method, path)
            for path, methods in spec["paths"].items()
            for method in methods if method in {"get", "post", "put", "patch", "delete"}
        }
        expected_ids = {
            spec["paths"][path][method]["operationId"] for method, path in expected
        }
        assert tested == expected_ids
