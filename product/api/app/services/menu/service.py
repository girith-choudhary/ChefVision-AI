import json
import logging
import re
import uuid
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import storage
from app.core.config import settings
from app.services.assistant.client import ModelClientError, subq_chat_completion
from app.services.documents import parse_document_url_async
from app.services.traces import service as trace_service
from app.services.traces.service import ChatTraceContext


logger = logging.getLogger(__name__)


def _row(result: Any) -> dict[str, Any] | None:
    row = result.mappings().first()
    return dict(row) if row else None


def _rows(result: Any) -> list[dict[str, Any]]:
    return [dict(row) for row in result.mappings()]


def _cost_values(ingredients: list[dict[str, Any]], price: Any) -> dict[str, Any]:
    recipe_cost = sum(
        Decimal(str(row["quantity"])) * Decimal(str(row["unit_cost"]))
        for row in ingredients
    )
    cost_per_portion = recipe_cost
    price_value = Decimal(str(price))
    food_cost_percent = float(cost_per_portion / price_value * 100) if price_value else None
    return {
        "recipe_cost": float(recipe_cost),
        "cost_per_portion": float(cost_per_portion),
        "food_cost_percent": food_cost_percent,
        "contribution_margin": float(price_value - cost_per_portion),
    }


async def get_recipes(
    session: AsyncSession,
    *,
    restaurant_id: int,
    recipe_type: str | None = None,
    active_only: bool = True,
) -> list[dict[str, Any]]:
    conditions = ["restaurant_id = :restaurant_id"]
    params: dict[str, Any] = {"restaurant_id": restaurant_id}
    if active_only:
        conditions.append("active = true")
    if recipe_type == "prep":
        conditions.append("category IN ('prep', 'prep_recipe', 'sub_recipe')")
    elif recipe_type == "finished":
        conditions.append("category NOT IN ('prep', 'prep_recipe', 'sub_recipe') OR category IS NULL")
    result = await session.execute(
        text(
            "SELECT id, restaurant_id, menu_id, name, category, description, price, active, created_at, updated_at "
            "FROM recipes WHERE " + " AND ".join(conditions) + " ORDER BY name"
        ),
        params,
    )
    rows = _rows(result)
    if not rows:
        return []
    ingredients = _rows(
        await session.execute(
            text(
                "SELECT ri.recipe_id, ri.quantity, "
                "COALESCE(latest.unit_cost, 0) AS unit_cost "
                "FROM recipe_items ri "
                "LEFT JOIN LATERAL ("
                "  SELECT unit_cost FROM item_costs c WHERE c.item_id = ri.item_id "
                "  ORDER BY effective_at DESC LIMIT 1"
                ") latest ON true "
                "WHERE ri.recipe_id = ANY(CAST(:recipe_ids AS bigint[]))"
            ),
            {"recipe_ids": [int(row["id"]) for row in rows]},
        )
    )
    ingredients_by_recipe: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for ingredient in ingredients:
        ingredients_by_recipe[int(ingredient["recipe_id"])].append(ingredient)
    for row in rows:
        row["recipe_type"] = "prep" if row["category"] in {"prep", "prep_recipe", "sub_recipe"} else "finished"
        row.update(_cost_values(ingredients_by_recipe.get(int(row["id"]), []), row["price"]))
    return rows


async def get_recipe_cost_details(
    session: AsyncSession, recipe_id: int, restaurant_id: int
) -> dict[str, Any]:
    recipe = _row(
        await session.execute(
            text(
                "SELECT id, restaurant_id, menu_id, name, category, description, price, active "
                "FROM recipes WHERE id = :id AND restaurant_id = :restaurant_id"
            ),
            {"id": recipe_id, "restaurant_id": restaurant_id},
        )
    )
    if not recipe:
        return {}
    rows = _rows(
        await session.execute(
            text(
                "SELECT ri.item_id, i.name AS ingredient_name, ri.quantity, i.base_unit, "
                "COALESCE(latest.unit_cost, 0) AS unit_cost "
                "FROM recipe_items ri "
                "JOIN items i ON i.id = ri.item_id "
                "LEFT JOIN LATERAL ("
                "  SELECT unit_cost FROM item_costs c WHERE c.item_id = ri.item_id "
                "  ORDER BY effective_at DESC LIMIT 1"
                ") latest ON true WHERE ri.recipe_id = :id"
            ),
            {"id": recipe_id},
        )
    )
    return {
        "recipe": recipe,
        "portions": 1.0,
        "ingredients": rows,
        **_cost_values(rows, recipe["price"]),
        "price": float(recipe["price"]),
        "yield_conversions": [],
    }


MAX_MENU_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_MENU_UPLOAD_FILES = 20

MENU_STRUCTURE_PROMPT = (
    "You convert parsed restaurant menu content into structured JSON. Return only a JSON object with "
    '{"restaurant_name": string|null, "currency": string|null, "dishes": [{'
    '"name": string, "description": string|null, "category": string|null, "price": number|null, '
    '"ingredients": [{"name": string, "quantity": number|null, "unit": string|null}], '
    '"allergens": [string], "dietary_tags": [string], "modifiers": [string], "notes": string|null'
    '}], "notes": string|null}. '
    "Use the menu's own sections as categories. Keep dish names as written. Use numeric prices "
    "without currency symbols. Never invent dishes or prices; use null when a price is not shown. "
    "Only list ingredients and quantities that are explicitly present in the menu; use null for an "
    "ingredient quantity that is not given."
)


def _menu_content_type(content_type: str | None) -> str:
    return (content_type or "").split(";")[0].strip().lower()


def _is_menu_upload_type(content_type: str) -> bool:
    return content_type.startswith("image/") or content_type == "application/pdf"


def _menu_price(value: Any) -> Decimal:
    price = _optional_decimal(value)
    if price is None:
        return Decimal("0")
    return max(price, Decimal("0")).quantize(Decimal("0.01"))


def _optional_decimal(value: Any) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    raw = str(value).strip()
    match = re.search(r"\d+(?:[.,]\d+)?", raw)
    if match is None:
        return None
    try:
        return Decimal(match.group(0).replace(",", "."))
    except InvalidOperation:
        return None


def _clean_text(value: Any, limit: int) -> str | None:
    if value is None or isinstance(value, (dict, list, bool)):
        return None
    cleaned = " ".join(str(value).split())
    return cleaned[:limit] or None


def _string_list(value: Any, limit: int) -> list[str]:
    if not isinstance(value, list):
        return []
    cleaned: list[str] = []
    for entry in value:
        text_value = _clean_text(entry, limit)
        if text_value and text_value not in cleaned:
            cleaned.append(text_value)
    return cleaned


def _menu_quantity(value: Any) -> Decimal | None:
    quantity = _optional_decimal(value)
    if quantity is None or quantity <= 0:
        return None
    return quantity.quantize(Decimal("0.0001"))


def _menu_upload_url(upload_id: Any) -> str:
    return f"/menu/uploads/{int(upload_id)}/file"


def _upload_response(row: dict[str, Any]) -> dict[str, Any]:
    data = {key: value for key, value in row.items() if key != "storage_key"}
    storage_key = row.get("storage_key")
    url = storage.presigned_url(storage_key) if storage_key else _menu_upload_url(row["id"])
    return {**data, "url": url}


def _menu_storage_key(restaurant_id: int, filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if not re.fullmatch(r"\.[a-z0-9]{1,8}", suffix):
        suffix = ""
    return f"menus/{restaurant_id}/{uuid.uuid4().hex}{suffix}"


def _json_object(content: str) -> dict[str, Any]:
    raw = content.strip()
    if raw.startswith("```"):
        lines = raw.splitlines()
        if lines:
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        raw = "\n".join(lines).strip()
    try:
        value = json.loads(raw)
    except ValueError:
        start = raw.find("{")
        end = raw.rfind("}")
        if start < 0 or end <= start:
            raise
        value = json.loads(raw[start : end + 1])
    if not isinstance(value, dict):
        raise ValueError("Menu response must be a JSON object")
    return value


def _normalize_menu_payload(menu: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(menu)
    normalized["restaurant_name"] = _clean_text(menu.get("restaurant_name"), 160)
    normalized["currency"] = _clean_text(menu.get("currency"), 3)
    normalized["notes"] = _clean_text(menu.get("notes"), 1000)

    dishes: list[dict[str, Any]] = []
    raw_dishes = menu.get("dishes")
    for dish in raw_dishes if isinstance(raw_dishes, list) else []:
        if not isinstance(dish, dict):
            continue
        name = _clean_text(dish.get("name"), 180)
        if not name:
            continue
        price = _optional_decimal(dish.get("price"))
        if price is not None:
            price = max(price, Decimal("0")).quantize(Decimal("0.01"))
        ingredients: list[dict[str, Any]] = []
        raw_ingredients = dish.get("ingredients")
        for ingredient in raw_ingredients if isinstance(raw_ingredients, list) else []:
            if not isinstance(ingredient, dict):
                continue
            ingredient_name = _clean_text(ingredient.get("name"), 180)
            if not ingredient_name:
                continue
            quantity = _optional_decimal(ingredient.get("quantity"))
            if quantity is not None:
                quantity = max(quantity, Decimal("0")).quantize(Decimal("0.0001"))
            ingredients.append(
                {
                    "name": ingredient_name,
                    "quantity": float(quantity) if quantity is not None else None,
                    "unit": _clean_text(ingredient.get("unit"), 24),
                }
            )
        dishes.append(
            {
                "name": name,
                "description": _clean_text(dish.get("description"), 2000),
                "category": _clean_text(dish.get("category"), 80),
                "price": float(price) if price is not None else None,
                "ingredients": ingredients,
                "allergens": _string_list(dish.get("allergens"), 40),
                "dietary_tags": _string_list(dish.get("dietary_tags"), 40),
                "modifiers": _string_list(dish.get("modifiers"), 40),
                "notes": _clean_text(dish.get("notes"), 500),
            }
        )
    normalized["dishes"] = dishes
    return normalized


def _prepare_menu_uploads(
    files: list[tuple[str | None, str | None, bytes]],
) -> list[tuple[str, str, bytes]]:
    if not files:
        raise HTTPException(422, "At least one menu file is required")
    if len(files) > MAX_MENU_UPLOAD_FILES:
        raise HTTPException(
            422, f"Menu uploads are limited to {MAX_MENU_UPLOAD_FILES} files"
        )
    prepared: list[tuple[str, str, bytes]] = []
    for filename, content_type, data in files:
        resolved_type = _menu_content_type(content_type)
        if not _is_menu_upload_type(resolved_type):
            raise HTTPException(415, "Menu uploads must be images or PDF files")
        if not data:
            raise HTTPException(422, f"Menu file {filename or 'upload'} is empty")
        if len(data) > MAX_MENU_UPLOAD_BYTES:
            raise HTTPException(413, "Menu uploads are limited to 10 MiB per file")
        prepared.append((filename or "menu", resolved_type, data))
    return prepared


async def get_menu_uploads(
    session: AsyncSession, restaurant_id: int
) -> list[dict[str, Any]]:
    result = await session.execute(
        text(
            "SELECT id, menu_id, filename, content_type, size_bytes, storage_key, extraction, created_at "
            "FROM menu_uploads WHERE restaurant_id = :restaurant_id "
            "ORDER BY created_at DESC, id DESC"
        ),
        {"restaurant_id": restaurant_id},
    )
    return [_upload_response(row) for row in _rows(result)]


async def get_menu_upload_file(
    session: AsyncSession, restaurant_id: int, upload_id: int
) -> tuple[str, bytes]:
    row = _row(
        await session.execute(
            text(
                "SELECT content_type, storage_key, file FROM menu_uploads "
                "WHERE id = :upload_id AND restaurant_id = :restaurant_id"
            ),
            {"upload_id": upload_id, "restaurant_id": restaurant_id},
        )
    )
    if row is None:
        raise HTTPException(404, "Menu upload not found")
    if row["storage_key"]:
        return row["content_type"], await storage.download_document(row["storage_key"])
    if row["file"]:
        return row["content_type"], row["file"]
    raise HTTPException(404, "Uploaded file not found")


async def _get_menu_row(
    session: AsyncSession, menu_id: int, restaurant_id: int
) -> dict[str, Any]:
    row = _row(
        await session.execute(
            text(
                "SELECT id, restaurant_id, status, document_urls, parsed_data, structured_data, "
                "error_message, uploaded_by, created_at, updated_at, processed_at "
                "FROM menus WHERE id = :menu_id AND restaurant_id = :restaurant_id"
            ),
            {"menu_id": menu_id, "restaurant_id": restaurant_id},
        )
    )
    if row is None:
        raise HTTPException(404, "Menu not found")
    return row


async def _mark_menu_failed(
    session: AsyncSession, menu_id: int, restaurant_id: int, message: str
) -> None:
    try:
        await session.rollback()
        await session.execute(
            text(
                "UPDATE menus SET status = 'failed', error_message = :error, "
                "updated_at = CURRENT_TIMESTAMP "
                "WHERE id = :menu_id AND restaurant_id = :restaurant_id"
            ),
            {
                "menu_id": menu_id,
                "restaurant_id": restaurant_id,
                "error": message[:1000],
            },
        )
        await session.commit()
    except Exception:
        await session.rollback()


async def _create_uploaded_menu(
    session: AsyncSession,
    *,
    restaurant_id: int,
    user_id: int,
    prepared: list[tuple[str, str, bytes]],
    status: str = "processing",
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    uploads: list[dict[str, Any]] = []
    uploaded_keys: list[str] = []
    try:
        for filename, content_type, data in prepared:
            storage_key = _menu_storage_key(restaurant_id, filename)
            url = await storage.upload_document(storage_key, data, content_type)
            uploaded_keys.append(storage_key)
            row = _row(
                await session.execute(
                    text(
                        "INSERT INTO menu_uploads "
                        "(restaurant_id, filename, content_type, size_bytes, storage_key, uploaded_by) "
                        "VALUES (:restaurant_id, :filename, :content_type, :size_bytes, :storage_key, :uploaded_by) "
                        "RETURNING id, filename, content_type, size_bytes, created_at"
                    ),
                    {
                        "restaurant_id": restaurant_id,
                        "filename": filename,
                        "content_type": content_type,
                        "size_bytes": len(data),
                        "storage_key": storage_key,
                        "uploaded_by": user_id,
                    },
                )
            )
            if row is None:
                raise RuntimeError("Menu upload insert returned no row")
            uploads.append({**row, "url": url})

        document_urls = [upload["url"] for upload in uploads]
        menu = _row(
            await session.execute(
                text(
                    "INSERT INTO menus (restaurant_id, status, document_urls, uploaded_by) "
                    "VALUES (:restaurant_id, :status, CAST(:document_urls AS jsonb), :uploaded_by) "
                    "RETURNING id, restaurant_id, status, document_urls, parsed_data, structured_data, "
                    "error_message, uploaded_by, created_at, updated_at, processed_at"
                ),
                {
                    "restaurant_id": restaurant_id,
                    "status": status,
                    "document_urls": json.dumps(document_urls),
                    "uploaded_by": user_id,
                },
            )
        )
        if menu is None:
            raise RuntimeError("Menu insert returned no row")
        await session.execute(
            text(
                "UPDATE menu_uploads SET menu_id = :menu_id "
                "WHERE id = ANY(CAST(:upload_ids AS bigint[]))"
            ),
            {"menu_id": menu["id"], "upload_ids": [int(upload["id"]) for upload in uploads]},
        )
        await session.commit()
    except Exception:
        await session.rollback()
        for key in uploaded_keys:
            try:
                await storage.delete_document(key)
            except Exception:
                pass
        raise

    for upload in uploads:
        upload["menu_id"] = menu["id"]
    return menu, uploads


async def _parse_uploaded_documents(
    session: AsyncSession,
    uploads: list[dict[str, Any]],
    trace_context: ChatTraceContext | None = None,
) -> tuple[str, dict[str, Any]]:
    sections: list[str] = []
    documents: list[dict[str, Any]] = []
    extractions: list[tuple[int, dict[str, Any]]] = []
    for upload in uploads:
        filename = upload["filename"]
        parse_span = await trace_service.start_llm_span(
            session,
            trace_context,
            name=f"Document parsing: {filename}",
            message=(
                f"filename={filename} content_type={upload['content_type']} "
                f"size={upload['size_bytes']}"
            ),
            model=settings.reducto_model,
            provider="reducto",
        )
        try:
            parsed = await parse_document_url_async(
                upload["url"],
                filename=filename,
                content_type=upload["content_type"],
                size_bytes=upload["size_bytes"],
            )
        except Exception as exc:
            await trace_service.fail_llm_span(session, parse_span, error=exc)
            raise
        parsed_text = (getattr(parsed, "text", "") or "").strip()
        await trace_service.finish_llm_span(
            session,
            parse_span,
            output_text=f"Extracted {len(parsed_text)} characters",
            usage={
                "prompt_tokens": int(upload["size_bytes"]) // 4,
                "completion_tokens": len(parsed_text) // 4,
                "total_tokens": (int(upload["size_bytes"]) + len(parsed_text)) // 4,
            },
        )
        if parsed_text:
            sections.append(f"--- {filename} ---\n{parsed_text}")
        document = {
            "upload_id": upload["id"],
            "filename": filename,
            "job_id": getattr(parsed, "job_id", None),
            "text": parsed_text,
        }
        documents.append(document)
        extraction = {**document, "result": getattr(parsed, "result", None)}
        extractions.append((int(upload["id"]), extraction))
        upload["extraction"] = extraction
    # Persist extraction only after all network parsing finishes so no DB
    # connection is held during slow external calls.
    for upload_id, extraction in extractions:
        await session.execute(
            text(
                "UPDATE menu_uploads SET extraction = CAST(:extraction AS jsonb) "
                "WHERE id = :upload_id"
            ),
            {
                "upload_id": upload_id,
                "extraction": json.dumps(extraction, default=str),
            },
        )
    await session.commit()
    combined_text = "\n\n".join(sections)
    return combined_text, {"text": combined_text, "documents": documents}


async def _extract_menu_structure(parsed_text: str) -> dict[str, Any]:
    try:
        completion = await subq_chat_completion(
            MENU_STRUCTURE_PROMPT,
            parsed_text,
            timeout=120,
        )
        content = completion["choices"][0]["message"]["content"]
        menu = _json_object(content)
    except (ModelClientError, KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(502, "Could not structure the menu") from exc
    return _normalize_menu_payload(menu)


async def _store_recipe_ingredients(
    session: AsyncSession,
    *,
    recipe_id: int,
    ingredients: Any,
) -> None:
    for ingredient in ingredients if isinstance(ingredients, list) else []:
        if not isinstance(ingredient, dict):
            continue
        name = _clean_text(ingredient.get("name"), 180)
        quantity = _menu_quantity(ingredient.get("quantity"))
        if not name or quantity is None:
            continue
        unit = _clean_text(ingredient.get("unit"), 24) or "ea"
        item_id = await session.scalar(
            text("SELECT id FROM items WHERE name = :name ORDER BY id LIMIT 1"),
            {"name": name},
        )
        if item_id is None:
            item_id = await session.scalar(
                text(
                    "INSERT INTO items (name, category, base_unit, active) "
                    "VALUES (:name, 'Uncategorized', :unit, true) "
                    "RETURNING id"
                ),
                {"name": name, "unit": unit},
            )
            if item_id is None:
                continue
        await session.execute(
            text(
                "INSERT INTO recipe_items "
                "(recipe_id, item_id, quantity, created_at, updated_at) "
                "VALUES (:recipe_id, :item_id, :quantity, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP) "
                "ON CONFLICT (recipe_id, item_id) DO UPDATE SET "
                "quantity = EXCLUDED.quantity, updated_at = CURRENT_TIMESTAMP"
            ),
            {"recipe_id": recipe_id, "item_id": item_id, "quantity": quantity},
        )


async def _store_menu_recipes(
    session: AsyncSession,
    *,
    restaurant_id: int,
    menu_id: int,
    dishes: Any,
) -> list[dict[str, Any]]:
    recipes: list[dict[str, Any]] = []
    for dish in dishes if isinstance(dishes, list) else []:
        if not isinstance(dish, dict):
            continue
        name = _clean_text(dish.get("name"), 180)
        if not name:
            continue
        category = _clean_text(dish.get("category"), 80)
        description = _clean_text(dish.get("description"), 2000)
        price = _menu_price(dish.get("price"))
        existing_id = await session.scalar(
            text(
                "SELECT id FROM recipes "
                "WHERE restaurant_id = :restaurant_id AND name = :name"
            ),
            {"restaurant_id": restaurant_id, "name": name},
        )
        if existing_id is None:
            result = await session.execute(
                text(
                    "INSERT INTO recipes "
                    "(restaurant_id, menu_id, name, category, description, price, active, created_at, updated_at) "
                    "VALUES (:restaurant_id, :menu_id, :name, :category, :description, :price, true, "
                    "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP) "
                    "RETURNING id, restaurant_id, menu_id, name, category, description, price, active, "
                    "created_at, updated_at"
                ),
                {
                    "restaurant_id": restaurant_id,
                    "menu_id": menu_id,
                    "name": name,
                    "category": category,
                    "description": description,
                    "price": price,
                },
            )
        else:
            result = await session.execute(
                text(
                    "UPDATE recipes SET menu_id = :menu_id, category = :category, "
                    "description = :description, price = :price, active = true, "
                    "updated_at = CURRENT_TIMESTAMP WHERE id = :id "
                    "RETURNING id, restaurant_id, menu_id, name, category, description, price, active, "
                    "created_at, updated_at"
                ),
                {
                    "id": existing_id,
                    "menu_id": menu_id,
                    "category": category,
                    "description": description,
                    "price": price,
                },
            )
        recipe = _row(result)
        if recipe is None:
            continue
        recipes.append(recipe)
        await _store_recipe_ingredients(
            session,
            recipe_id=int(recipe["id"]),
            ingredients=dish.get("ingredients"),
        )
    return recipes


async def upload_menu(
    session: AsyncSession,
    *,
    restaurant_id: int,
    user_id: int,
    files: list[tuple[str | None, str | None, bytes]],
    parse: bool = True,
) -> dict[str, Any]:
    """Upload documents, create a menu record, parse them, and persist the structure."""
    prepared = _prepare_menu_uploads(files)
    filenames = [filename for filename, _, _ in prepared]
    total_bytes = sum(len(data) for _, _, data in prepared)
    trace_context = await trace_service.start_chat_turn(
        session,
        f"Menu upload: {', '.join(filenames)}",
        channel="document_upload",
        metadata={
            "flow": "menu_upload",
            "files": filenames,
            "file_count": len(filenames),
        },
        restaurant_id=restaurant_id,
    )
    upload_span = await trace_service.start_llm_span(
        session,
        trace_context,
        name="Document upload",
        message=f"Uploading {len(prepared)} file(s) ({total_bytes} bytes)",
        model="pipeline",
        provider="chefvision",
    )
    try:
        menu, uploads = await _create_uploaded_menu(
            session,
            restaurant_id=restaurant_id,
            user_id=user_id,
            prepared=prepared,
            status="processing" if parse else "uploaded",
        )
    except Exception as exc:
        await trace_service.fail_llm_span(session, upload_span, error=exc)
        await trace_service.fail_chat_turn(session, trace_context, error=exc)
        raise
    await trace_service.finish_llm_span(
        session,
        upload_span,
        output_text=f"Stored {len(uploads)} file(s) for menu #{menu['id']}",
    )
    if not parse:
        await trace_service.finish_chat_turn(
            session,
            trace_context,
            reply=f"Uploaded {len(uploads)} file(s). Parsing deferred.",
        )
        return {"menu": menu, "uploads": uploads, "recipes": []}
    return await parse_menu(
        session,
        menu_id=int(menu["id"]),
        restaurant_id=restaurant_id,
        trace_context=trace_context,
    )


async def _load_menu_uploads(
    session: AsyncSession, menu_id: int, restaurant_id: int
) -> list[dict[str, Any]]:
    result = await session.execute(
        text(
            "SELECT id, menu_id, filename, content_type, size_bytes, storage_key, extraction, created_at "
            "FROM menu_uploads WHERE menu_id = :menu_id AND restaurant_id = :restaurant_id "
            "ORDER BY created_at, id"
        ),
        {"menu_id": menu_id, "restaurant_id": restaurant_id},
    )
    return [_upload_response(row) for row in _rows(result)]


async def ensure_menu_for_parse(
    session: AsyncSession, *, menu_id: int, restaurant_id: int
) -> None:
    await _get_menu_row(session, menu_id, restaurant_id)
    uploads = await _load_menu_uploads(session, menu_id, restaurant_id)
    if not uploads:
        raise HTTPException(422, "No uploaded files found for this menu")


async def parse_menu(
    session: AsyncSession,
    *,
    menu_id: int,
    restaurant_id: int,
    trace_context: ChatTraceContext | None = None,
) -> dict[str, Any]:
    await _get_menu_row(session, menu_id, restaurant_id)
    uploads = await _load_menu_uploads(session, menu_id, restaurant_id)
    if not uploads:
        raise HTTPException(422, "No uploaded files found for this menu")
    if trace_context is None:
        filenames = [upload["filename"] for upload in uploads]
        trace_context = await trace_service.start_chat_turn(
            session,
            f"Menu parse: {', '.join(filenames)}",
            channel="document_upload",
            metadata={
                "flow": "menu_parse",
                "menu_id": menu_id,
                "files": filenames,
                "file_count": len(filenames),
            },
            restaurant_id=restaurant_id,
        )
    try:
        await session.execute(
            text(
                "UPDATE menus SET status = 'processing', error_message = NULL, "
                "updated_at = CURRENT_TIMESTAMP "
                "WHERE id = :menu_id AND restaurant_id = :restaurant_id"
            ),
            {"menu_id": menu_id, "restaurant_id": restaurant_id},
        )
        await session.commit()

        parsed_text, parsed_data = await _parse_uploaded_documents(
            session, uploads, trace_context
        )
        if not parsed_text:
            raise HTTPException(422, "No menu text could be read from the uploaded files")
        await session.execute(
            text(
                "UPDATE menus SET parsed_data = CAST(:parsed_data AS jsonb), "
                "updated_at = CURRENT_TIMESTAMP "
                "WHERE id = :menu_id AND restaurant_id = :restaurant_id"
            ),
            {
                "menu_id": menu_id,
                "restaurant_id": restaurant_id,
                "parsed_data": json.dumps(parsed_data, default=str),
            },
        )
        await session.commit()

        structure_span = await trace_service.start_llm_span(
            session,
            trace_context,
            name="Menu structuring",
            message=f"menu_id={menu_id} text_length={len(parsed_text)}",
            model=settings.subq_decision_model,
            provider="subq",
        )
        try:
            structured = await _extract_menu_structure(parsed_text)
        except Exception as exc:
            await trace_service.fail_llm_span(session, structure_span, error=exc)
            raise
        dishes = structured.get("dishes")
        await trace_service.finish_llm_span(
            session,
            structure_span,
            output_text=(
                f"Structured {len(dishes) if isinstance(dishes, list) else 0} dishes"
            ),
        )
        recipes = await _store_menu_recipes(
            session,
            restaurant_id=restaurant_id,
            menu_id=menu_id,
            dishes=structured.get("dishes"),
        )
        await session.execute(
            text(
                "UPDATE menus SET status = 'completed', structured_data = CAST(:structured_data AS jsonb), "
                "error_message = NULL, processed_at = CURRENT_TIMESTAMP, "
                "updated_at = CURRENT_TIMESTAMP "
                "WHERE id = :menu_id AND restaurant_id = :restaurant_id"
            ),
            {
                "menu_id": menu_id,
                "restaurant_id": restaurant_id,
                "structured_data": json.dumps(structured, default=str),
            },
        )
        await session.commit()
    except HTTPException as exc:
        logger.warning("Menu %s parse failed: %s", menu_id, exc.detail)
        await _mark_menu_failed(session, menu_id, restaurant_id, str(exc.detail))
        await trace_service.fail_chat_turn(session, trace_context, error=exc)
        raise
    except Exception as exc:
        logger.exception("Menu %s parse failed", menu_id)
        await _mark_menu_failed(
            session, menu_id, restaurant_id, "Could not process the menu"
        )
        await trace_service.fail_chat_turn(session, trace_context, error=exc)
        raise HTTPException(502, "Could not read the menu") from exc

    await trace_service.finish_chat_turn(
        session,
        trace_context,
        reply=f"Parsed {len(uploads)} file(s) into {len(recipes)} dishes.",
    )
    return {
        "menu": await _get_menu_row(session, menu_id, restaurant_id),
        "uploads": uploads,
        "recipes": recipes,
    }


async def parse_menu_in_background(menu_id: int, restaurant_id: int) -> None:
    from app.core.db import SessionLocal

    async with SessionLocal() as session:
        try:
            await session.execute(
                text("SELECT set_config('app.restaurant_id', :restaurant_id, true)"),
                {"restaurant_id": str(restaurant_id)},
            )
            await parse_menu(
                session,
                menu_id=menu_id,
                restaurant_id=restaurant_id,
            )
        except Exception:
            logger.exception("Background parse failed for menu %s", menu_id)
