"""Persistence for raw onboarding interactions and canonical projections."""

from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.onboarding.constants import REQUIRED_STEPS
from app.services.onboarding.schemas import OnboardingInteractionOut, OnboardingState


def _json_value(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


def _completed_steps(interactions: list[OnboardingInteractionOut]) -> list[str]:
    present = {interaction.step for interaction in interactions}
    return [step for step in REQUIRED_STEPS if step in present]


def _progress(
    completed: list[str], restaurant_name: str | None, has_interactions: bool
) -> tuple[bool, str | None]:
    if has_interactions:
        is_complete = len(completed) == len(REQUIRED_STEPS)
    else:
        # Users that predate onboarding keep access without interaction rows.
        is_complete = bool((restaurant_name or "").strip())
    if is_complete:
        return True, None
    next_step = next(step for step in REQUIRED_STEPS if step not in completed)
    return False, next_step


async def load_state(
    session: AsyncSession, user_id: int, restaurant_id: int
) -> OnboardingState:
    rows = (
        await session.execute(
            text(
                "SELECT id, user_id, restaurant_id, step, responses, created_at, updated_at "
                "FROM onboarding_interactions "
                "WHERE user_id = :user_id AND restaurant_id = :restaurant_id "
                "ORDER BY created_at, id"
            ),
            {"user_id": user_id, "restaurant_id": restaurant_id},
        )
    ).mappings()
    interactions = [
        OnboardingInteractionOut(
            id=row["id"],
            user_id=row["user_id"],
            restaurant_id=row["restaurant_id"],
            step=row["step"],
            responses=_json_value(row["responses"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
        for row in rows
    ]
    restaurant_name = (
        await session.execute(
            text("SELECT name FROM restaurants WHERE id = :restaurant_id"),
            {"restaurant_id": restaurant_id},
        )
    ).scalar_one_or_none()
    completed = _completed_steps(interactions)
    is_complete, next_step = _progress(
        completed, restaurant_name, bool(interactions)
    )
    return OnboardingState(
        restaurant_id=restaurant_id,
        required_steps=list(REQUIRED_STEPS),
        completed_steps=completed,
        onboarding_completed=is_complete,
        next_step=next_step,
        interactions=interactions,
    )


async def record_interaction(
    session: AsyncSession,
    user_id: int,
    restaurant_id: int,
    step: str,
    responses: Any,
) -> None:
    await session.execute(
        text(
            "INSERT INTO onboarding_interactions "
            "(user_id, restaurant_id, step, responses) "
            "VALUES (:user_id, :restaurant_id, :step, CAST(:responses AS jsonb)) "
            "ON CONFLICT (user_id, restaurant_id, step) DO UPDATE SET "
            "responses = EXCLUDED.responses, updated_at = CURRENT_TIMESTAMP"
        ),
        {
            "user_id": user_id,
            "restaurant_id": restaurant_id,
            "step": step,
            "responses": json.dumps(responses),
        },
    )
    if step == "restaurant":
        await _project_restaurant(session, restaurant_id, responses)
    elif step == "personnel":
        await _project_personnel(session, restaurant_id, responses)


def _clip(value: str, length: int) -> str:
    return value.strip()[:length]


def _optional_text(value: Any, length: int) -> str | None:
    if value is None:
        return None
    text_value = str(value).strip()
    return text_value[:length] if text_value else None


def _first_text(source: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    for key in keys:
        value = source.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _restaurant_name(responses: Any) -> str | None:
    if not isinstance(responses, dict):
        return None
    name = _first_text(responses, ("name", "restaurant_name", "restaurantName", "title"))
    if name:
        return _clip(name, 160)
    for key in ("restaurant", "details", "profile"):
        nested = responses.get(key)
        if isinstance(nested, dict):
            name = _restaurant_name(nested)
            if name:
                return name
    return None


async def _project_restaurant(
    session: AsyncSession, restaurant_id: int, responses: Any
) -> None:
    name = _restaurant_name(responses)
    if name:
        await session.execute(
            text("UPDATE restaurants SET name = :name WHERE id = :restaurant_id"),
            {"name": name, "restaurant_id": restaurant_id},
        )


def _personnel_items(responses: Any) -> list[dict[str, Any]]:
    if isinstance(responses, list):
        return [item for item in responses if isinstance(item, dict)]
    if not isinstance(responses, dict):
        return []
    for key in ("employees", "personnel", "staff", "team", "members"):
        value = responses.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
    if any(key in responses for key in ("name", "full_name", "email")):
        return [responses]
    return []


def _employee_name(item: dict[str, Any], index: int) -> str:
    name = _first_text(item, ("name", "full_name", "fullName"))
    if name:
        return _clip(name, 180)
    parts = [
        str(item.get(key)).strip()
        for key in ("first_name", "last_name")
        if isinstance(item.get(key), str) and str(item.get(key)).strip()
    ]
    if parts:
        return _clip(" ".join(parts), 180)
    email = _optional_text(item.get("email"), 254)
    return _clip(email or f"Team member {index}", 180)


def _decimal(value: Any) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal("0")
    return amount if amount >= 0 else Decimal("0")


def _boolean(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() not in ("", "0", "false", "no", "off")
    return bool(value)


def _pay_type(value: Any) -> str:
    pay_type = _optional_text(value, 16)
    return pay_type.lower() if pay_type else "hourly"


def _currency(value: Any) -> str:
    currency = _optional_text(value, 3)
    if currency and len(currency) == 3:
        return currency.upper()
    return "USD"


async def _project_personnel(
    session: AsyncSession, restaurant_id: int, responses: Any
) -> None:
    for index, item in enumerate(_personnel_items(responses), start=1):
        employee_number = _first_text(item, ("employee_number", "employeeNumber", "id"))
        employee_number = _clip(employee_number, 40) if employee_number else f"EMP-{index:04d}"
        name = _employee_name(item, index)
        email = _optional_text(item.get("email"), 254)
        phone = _optional_text(item.get("phone") or item.get("phone_number"), 40)
        role = _first_text(item, ("role", "position", "job_title", "jobTitle")) or "staff"
        role = _clip(role, 80)
        pay_type = _pay_type(item.get("pay_type") or item.get("payType"))
        pay_rate = _decimal(item.get("pay_rate") or item.get("payRate"))
        currency = _currency(item.get("currency"))
        active = _boolean(item.get("active", True))

        existing_id = (
            await session.execute(
                text(
                    "SELECT id FROM employees "
                    "WHERE restaurant_id = :restaurant_id AND employee_number = :employee_number "
                    "LIMIT 1"
                ),
                {
                    "restaurant_id": restaurant_id,
                    "employee_number": employee_number,
                },
            )
        ).scalar_one_or_none()
        if existing_id is None and email:
            existing_id = (
                await session.execute(
                    text(
                        "SELECT id FROM employees "
                        "WHERE restaurant_id = :restaurant_id AND lower(email) = lower(:email) "
                        "LIMIT 1"
                    ),
                    {"restaurant_id": restaurant_id, "email": email},
                )
            ).scalar_one_or_none()

        values = {
            "restaurant_id": restaurant_id,
            "employee_number": employee_number,
            "name": name,
            "email": email,
            "phone": phone,
            "role": role,
            "pay_type": pay_type,
            "pay_rate": pay_rate,
            "currency": currency,
            "active": active,
        }
        if existing_id is not None:
            await session.execute(
                text(
                    "UPDATE employees SET "
                    "employee_number = :employee_number, name = :name, email = :email, "
                    "phone = :phone, role = :role, pay_type = :pay_type, "
                    "pay_rate = :pay_rate, currency = :currency, active = :active "
                    "WHERE id = :employee_id"
                ),
                {"employee_id": existing_id, **values},
            )
        else:
            await session.execute(
                text(
                    "INSERT INTO employees "
                    "(restaurant_id, employee_number, name, email, phone, role, "
                    "pay_type, pay_rate, currency, active) "
                    "VALUES (:restaurant_id, :employee_number, :name, :email, :phone, :role, "
                    ":pay_type, :pay_rate, :currency, :active)"
                ),
                values,
            )
