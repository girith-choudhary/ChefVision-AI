"""Menu upload endpoint: document URLs, menu records, AI structuring, and persistence."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import asyncpg
import jwt
import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.auth_support import database_settings


def _jwt_settings(monkeypatch, secret: str) -> None:
    monkeypatch.setattr(app.state.settings, "auth_jwt_secret", secret)
    monkeypatch.setattr(app.state.settings, "auth_jwt_algorithm", "HS256")
    monkeypatch.setattr(app.state.settings, "auth_jwt_issuer", "")
    monkeypatch.setattr(app.state.settings, "auth_jwt_audience", "")


def _headers(user_id: int, secret: str) -> dict[str, str]:
    token = jwt.encode(
        {"sub": str(user_id), "exp": datetime.now(UTC) + timedelta(minutes=5)},
        secret,
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


async def _create_member(email_prefix: str) -> tuple[int, int]:
    connection = await asyncpg.connect(**database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        restaurant_id = await connection.fetchval(
            "INSERT INTO restaurants (name) VALUES ($1) RETURNING id",
            f"Menu Upload {uuid.uuid4().hex[:8]}",
        )
        user_id = await connection.fetchval(
            "INSERT INTO users (email) VALUES ($1) RETURNING id",
            f"{email_prefix}@example.test",
        )
        membership_id = await connection.fetchval(
            "INSERT INTO restaurant_memberships (user_id, restaurant_id, role) "
            "VALUES ($1, $2, 'manager') RETURNING id",
            user_id,
            restaurant_id,
        )
        for key in ("menu.recipes.create", "menu.recipes.read", "menu.read"):
            await connection.execute(
                "INSERT INTO membership_permissions "
                "(restaurant_id, membership_id, permission_key, effect, granted_by) "
                "VALUES ($1, $2, $3, 'allow', $4)",
                restaurant_id,
                membership_id,
                key,
                user_id,
            )
        return user_id, restaurant_id
    finally:
        await connection.close()


async def _delete_member(
    user_id: int, restaurant_id: int, item_names: list[str] | None = None
) -> None:
    connection = await asyncpg.connect(**database_settings())
    try:
        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
        await connection.execute(
            "DELETE FROM recipe_items WHERE recipe_id IN "
            "(SELECT id FROM recipes WHERE restaurant_id = $1)",
            restaurant_id,
        )
        await connection.execute("DELETE FROM menu_uploads WHERE restaurant_id = $1", restaurant_id)
        await connection.execute("DELETE FROM recipes WHERE restaurant_id = $1", restaurant_id)
        await connection.execute("DELETE FROM menus WHERE restaurant_id = $1", restaurant_id)
        if item_names:
            await connection.execute("DELETE FROM items WHERE name = ANY($1)", item_names)
        await connection.execute("DELETE FROM audit_log WHERE user_id = $1", user_id)
        await connection.execute("DELETE FROM audit_log WHERE restaurant_id = $1", restaurant_id)
        await connection.execute("DELETE FROM users WHERE id = $1", user_id)
        await connection.execute("DELETE FROM restaurants WHERE id = $1", restaurant_id)
    finally:
        await connection.close()


def test_menu_upload_extracts_dishes_and_creates_recipes(monkeypatch):
    email_prefix = f"menu-upload-{uuid.uuid4().hex}"
    secret = "menu-upload-secret-that-is-at-least-32-bytes"
    _jwt_settings(monkeypatch, secret)
    ingredient_name = f"Test Mozzarella {uuid.uuid4().hex[:8]}"

    menu_payload = {
        "restaurant_name": "Carmel",
        "currency": "USD",
        "dishes": [
            {
                "name": "Margherita",
                "description": "Tomato, mozzarella",
                "price": "$17",
                "category": "Pizza",
                "ingredients": [
                    {"name": ingredient_name, "quantity": 100, "unit": "g"},
                    {"name": "Tomato Sauce", "quantity": None, "unit": None},
                ],
                "allergens": ["Dairy"],
                "dietary_tags": ["Vegetarian"],
                "modifiers": ["Extra basil"],
            },
            {
                "name": "Penne Arrabbiata",
                "description": None,
                "price": 18,
                "category": "Pasta",
                "ingredients": [],
                "allergens": ["Gluten"],
                "dietary_tags": [],
                "modifiers": [],
            },
        ],
        "notes": "Dinner menu",
    }

    async def scenario():
        user_id, restaurant_id = await _create_member(email_prefix)
        try:
            headers = _headers(user_id, secret)
            stored_objects: dict[str, bytes] = {}

            async def fake_upload(key: str, data: bytes, content_type: str) -> str:
                stored_objects[key] = data
                return f"https://storage.neon.test/{key}?signed=1"

            def fake_presign(key: str) -> str:
                return f"https://storage.neon.test/{key}?signed=1"

            async def fake_download(key: str) -> bytes:
                return stored_objects[key]

            async def fake_delete(key: str) -> None:
                stored_objects.pop(key, None)

            fake_parse = AsyncMock(
                side_effect=[
                    SimpleNamespace(
                        text="Pizza\nMargherita $17\nPasta\nPenne Arrabbiata $18",
                        job_id="parse-job-1",
                        result={"chunks": ["page one"]},
                    ),
                    SimpleNamespace(
                        text="Dessert\nTiramisu $12",
                        job_id="parse-job-2",
                        result={"chunks": ["page two"]},
                    ),
                ]
            )
            fake_completion = AsyncMock(
                return_value={
                    "choices": [
                        {"message": {"content": json.dumps(menu_payload)}}
                    ]
                }
            )
            with (
                patch("app.core.storage.upload_document", new=fake_upload),
                patch("app.core.storage.presigned_url", new=fake_presign),
                patch("app.core.storage.download_document", new=fake_download),
                patch("app.core.storage.delete_document", new=fake_delete),
                patch("app.services.menu.service.parse_document_url_async", new=fake_parse),
                patch("app.services.menu.service.subq_chat_completion", new=fake_completion),
            ):
                with TestClient(app) as client:
                    response = client.post(
                        "/menu/uploads",
                        headers=headers,
                        files=[
                            ("files", ("page-1.png", b"page-one", "image/png")),
                            ("files", ("page-2.pdf", b"page-two", "application/pdf")),
                        ],
                    )
                    assert response.status_code == 201, response.text
                    body = response.json()
                    assert len(body["uploads"]) == 2
                    assert all(upload["menu_id"] == body["menu"]["id"] for upload in body["uploads"])
                    assert all(
                        upload["url"].startswith("https://storage.neon.test/")
                        for upload in body["uploads"]
                    )
                    assert set(stored_objects.values()) == {b"page-one", b"page-two"}
                    assert body["menu"]["status"] == "completed"
                    assert body["menu"]["document_urls"] == [upload["url"] for upload in body["uploads"]]
                    assert body["menu"]["parsed_data"]["text"].startswith("--- page-1.png ---")
                    assert body["menu"]["structured_data"]["restaurant_name"] == "Carmel"
                    assert body["menu"]["structured_data"]["dishes"][0]["ingredients"][1]["quantity"] is None
                    assert [recipe["name"] for recipe in body["recipes"]] == [
                        "Margherita",
                        "Penne Arrabbiata",
                    ]
                    assert body["recipes"][0]["price"] == 17
                    assert body["recipes"][0]["description"] == "Tomato, mozzarella"
                    assert body["recipes"][0]["menu_id"] == body["menu"]["id"]
                    assert fake_parse.await_count == 2
                    assert [call.args[0] for call in fake_parse.await_args_list] == [
                        upload["url"] for upload in body["uploads"]
                    ]
                    assert fake_completion.await_count == 1

                    listed = client.get("/menu", headers=headers)
                    assert listed.status_code == 200, listed.text
                    names = {recipe["name"] for recipe in listed.json()}
                    assert names == {"Margherita", "Penne Arrabbiata"}
                    assert next(
                        recipe for recipe in listed.json() if recipe["name"] == "Margherita"
                    )["description"] == "Tomato, mozzarella"

                    uploads = client.get("/menu/uploads", headers=headers)
                    assert uploads.status_code == 200, uploads.text
                    upload_rows = uploads.json()
                    assert len(upload_rows) == 2
                    assert all(
                        upload["url"].startswith("https://storage.neon.test/")
                        for upload in upload_rows
                    )
                    assert {upload["extraction"]["job_id"] for upload in upload_rows} == {
                        "parse-job-1",
                        "parse-job-2",
                    }

                    downloaded = client.get(
                        f"/menu/uploads/{upload_rows[0]['id']}/file", headers=headers
                    )
                    assert downloaded.status_code == 200, downloaded.text
                    assert downloaded.content in {b"page-one", b"page-two"}

                    rejected = client.post(
                        "/menu/uploads",
                        headers=headers,
                        files=[("files", ("notes.txt", b"hello", "text/plain"))],
                    )
                    assert rejected.status_code == 415, rejected.text

                    connection = await asyncpg.connect(**database_settings())
                    try:
                        await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
                        menu_row = await connection.fetchrow(
                            "SELECT id, status, document_urls, structured_data FROM menus WHERE id = $1",
                            body["menu"]["id"],
                        )
                        assert menu_row["status"] == "completed"
                        document_urls = (
                            json.loads(menu_row["document_urls"])
                            if isinstance(menu_row["document_urls"], str)
                            else menu_row["document_urls"]
                        )
                        structured_data = (
                            json.loads(menu_row["structured_data"])
                            if isinstance(menu_row["structured_data"], str)
                            else menu_row["structured_data"]
                        )
                        assert len(document_urls) == 2
                        assert structured_data["dishes"][0]["allergens"] == ["Dairy"]

                        upload_row = await connection.fetchrow(
                            "SELECT storage_key, file FROM menu_uploads WHERE id = $1",
                            upload_rows[0]["id"],
                        )
                        assert upload_row["storage_key"].startswith(
                            f"menus/{restaurant_id}/"
                        )
                        assert upload_row["file"] is None

                        recipe_id = body["recipes"][0]["id"]
                        recipe_row = await connection.fetchrow(
                            "SELECT menu_id, description FROM recipes WHERE id = $1",
                            recipe_id,
                        )
                        assert recipe_row["menu_id"] == body["menu"]["id"]
                        assert recipe_row["description"] == "Tomato, mozzarella"

                        ingredient_row = await connection.fetchrow(
                            "SELECT ri.quantity, i.base_unit FROM recipe_items ri "
                            "JOIN items i ON i.id = ri.item_id "
                            "WHERE ri.recipe_id = $1 AND i.name = $2",
                            recipe_id,
                            ingredient_name,
                        )
                        assert float(ingredient_row["quantity"]) == 100
                        assert ingredient_row["base_unit"] == "g"
                    finally:
                        await connection.close()
        finally:
            await _delete_member(user_id, restaurant_id, [ingredient_name])

    asyncio.run(scenario())
