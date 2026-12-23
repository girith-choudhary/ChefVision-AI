import asyncio
import json
import uuid

import asyncpg
import httpx

from app.main import app
from tests.auth_support import database_settings


def _json_value(value):
    return json.loads(value) if isinstance(value, str) else value


def test_signup_creates_restaurant_shell_and_records_onboarding_interactions(monkeypatch):
    secret = "onboarding-test-secret-at-least-32-bytes"
    monkeypatch.setattr(app.state.settings, "auth_jwt_secret", secret)
    monkeypatch.setattr(app.state.settings, "auth_jwt_algorithm", "HS256")
    monkeypatch.setattr(app.state.settings, "auth_jwt_issuer", "")
    monkeypatch.setattr(app.state.settings, "auth_jwt_audience", "")

    email = f"onboarding-{uuid.uuid4().hex}@example.test"
    password = "onboarding-password"

    async def scenario():
        connection = await asyncpg.connect(**database_settings())
        user_id = None
        restaurant_id = None
        try:
            await connection.execute("SELECT set_config('app.bypass_rls', 'on', false)")
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                signup = await client.post(
                    "/auth/signup", json={"email": email.upper(), "password": password}
                )
                assert signup.status_code == 201, signup.text
                created = signup.json()["user"]
                token = signup.json()["access_token"]
                headers = {"Authorization": f"Bearer {token}"}
                assert created["email"] == email
                assert created["restaurant_id"] is not None
                assert created["restaurant_name"] is None
                assert created["role"] == "manager"
                assert created["onboarding_completed"] is False
                assert created["onboarding_next_step"] == "restaurant"
                restaurant_id = created["restaurant_id"]

                user_id = await connection.fetchval(
                    "SELECT id FROM users WHERE lower(email) = $1", email
                )
                assert user_id is not None
                assert (
                    await connection.fetchval(
                        "SELECT name FROM restaurants WHERE id = $1", restaurant_id
                    )
                    == ""
                )
                assert (
                    await connection.fetchval(
                        "SELECT role FROM restaurant_memberships "
                        "WHERE user_id = $1 AND restaurant_id = $2",
                        user_id,
                        restaurant_id,
                    )
                    == "manager"
                )
                assert (
                    await connection.fetchval(
                        "SELECT count(*) FROM membership_permissions WHERE membership_id = ("
                        "  SELECT id FROM restaurant_memberships "
                        "  WHERE user_id = $1 AND restaurant_id = $2"
                        ")",
                        user_id,
                        restaurant_id,
                    )
                    > 0
                )
                assert (
                    await connection.fetchval(
                        "SELECT count(*) FROM onboarding_interactions WHERE user_id = $1",
                        user_id,
                    )
                    == 0
                )
                assert not await connection.fetchval(
                    "SELECT exists ("
                    "  SELECT 1 FROM information_schema.columns "
                    "  WHERE table_schema = 'public' AND table_name = 'users' "
                    "  AND column_name = 'onboarding_status'"
                    ")"
                )

                duplicate = await client.post(
                    "/auth/signup", json={"email": email, "password": password}
                )
                assert duplicate.status_code == 409

                login = await client.post(
                    "/auth/login", json={"email": email.upper(), "password": password}
                )
                assert login.status_code == 200, login.text
                logged_in = login.json()["user"]
                assert logged_in["onboarding_completed"] is False
                assert logged_in["onboarding_next_step"] == "restaurant"
                assert logged_in["restaurant_id"] == restaurant_id
                assert logged_in["restaurant_name"] is None

                superseded = await client.get("/onboarding", headers=headers)
                assert superseded.status_code == 401
                headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

                initial_state = await client.get("/onboarding", headers=headers)
                assert initial_state.status_code == 200, initial_state.text
                assert initial_state.json()["completed_steps"] == []
                assert initial_state.json()["next_step"] == "restaurant"

                blocked = await client.get("/auth/context", headers=headers)
                assert blocked.status_code == 403

                restaurant_payload = {"name": "Test Kitchen", "city": "Carmel"}
                restaurant_step = await client.post(
                    "/onboarding/interactions",
                    headers=headers,
                    json={"step": "restaurant", "responses": restaurant_payload},
                )
                assert restaurant_step.status_code == 200, restaurant_step.text
                state = restaurant_step.json()
                assert state["completed_steps"] == ["restaurant"]
                assert state["onboarding_completed"] is False
                assert state["next_step"] == "personnel"
                assert (
                    await connection.fetchval(
                        "SELECT name FROM restaurants WHERE id = $1", restaurant_id
                    )
                    == "Test Kitchen"
                )
                stored = await connection.fetchval(
                    "SELECT responses FROM onboarding_interactions "
                    "WHERE user_id = $1 AND restaurant_id = $2 AND step = 'restaurant'",
                    user_id,
                    restaurant_id,
                )
                assert _json_value(stored) == restaurant_payload
                assert (await client.get("/auth/context", headers=headers)).status_code == 403

                invalid = await client.post(
                    "/onboarding/interactions",
                    headers=headers,
                    json={"step": "unknown", "responses": {}},
                )
                assert invalid.status_code == 422

                personnel_payload = {
                    "employees": [
                        {
                            "name": "Ada Chef",
                            "email": "ada@example.test",
                            "phone": "555-0100",
                            "role": "Head Chef",
                            "pay_rate": 25.5,
                        },
                        {"name": "Ben Prep", "role": "Prep"},
                    ]
                }
                personnel_step = await client.post(
                    "/onboarding/interactions",
                    headers=headers,
                    json={"step": "personnel", "responses": personnel_payload},
                )
                assert personnel_step.status_code == 200, personnel_step.text
                state = personnel_step.json()
                assert state["completed_steps"] == ["restaurant", "personnel"]
                assert state["next_step"] == "goals"
                employees = await connection.fetch(
                    "SELECT employee_number, name, email, role, pay_rate "
                    "FROM employees WHERE restaurant_id = $1 ORDER BY employee_number",
                    restaurant_id,
                )
                assert len(employees) == 2
                assert employees[0]["name"] == "Ada Chef"
                assert employees[0]["email"] == "ada@example.test"
                assert employees[0]["role"] == "Head Chef"
                assert float(employees[0]["pay_rate"]) == 25.5

                personnel_payload["employees"][0]["name"] = "Ada Chef Updated"
                updated_personnel = await client.post(
                    "/onboarding/interactions",
                    headers=headers,
                    json={"step": "personnel", "responses": personnel_payload},
                )
                assert updated_personnel.status_code == 200, updated_personnel.text
                assert (
                    await connection.fetchval(
                        "SELECT count(*) FROM employees WHERE restaurant_id = $1",
                        restaurant_id,
                    )
                    == 2
                )
                assert (
                    await connection.fetchval(
                        "SELECT name FROM employees WHERE restaurant_id = $1 "
                        "AND employee_number = 'EMP-0001'",
                        restaurant_id,
                    )
                    == "Ada Chef Updated"
                )
                assert (await client.get("/auth/context", headers=headers)).status_code == 403

                goals_payload = {"goals": ["inventory", "forecasting"]}
                goals_step = await client.post(
                    "/onboarding/interactions",
                    headers=headers,
                    json={"step": "goals", "responses": goals_payload},
                )
                assert goals_step.status_code == 200, goals_step.text
                state = goals_step.json()
                assert state["completed_steps"] == ["restaurant", "personnel", "goals"]
                assert state["onboarding_completed"] is True
                assert state["next_step"] is None

                context = await client.get("/auth/context", headers=headers)
                assert context.status_code == 200, context.text
                assert context.json()["restaurant_id"] == restaurant_id

                onboarding = await client.get("/onboarding", headers=headers)
                assert onboarding.status_code == 200, onboarding.text
                assert len(onboarding.json()["interactions"]) == 3
                goals_row = next(
                    row
                    for row in onboarding.json()["interactions"]
                    if row["step"] == "goals"
                )
                assert goals_row["responses"] == goals_payload

                restaurants = await client.get("/auth/restaurants", headers=headers)
                assert restaurants.status_code == 200, restaurants.text
                assert restaurants.json() == [
                    {
                        "restaurant_id": restaurant_id,
                        "name": "Test Kitchen",
                        "role": "manager",
                    }
                ]
        finally:
            if user_id is not None:
                await connection.execute(
                    "DELETE FROM audit_log WHERE user_id = $1", user_id
                )
            if restaurant_id is not None:
                await connection.execute(
                    "DELETE FROM audit_log WHERE restaurant_id = $1", restaurant_id
                )
            if user_id is not None:
                await connection.execute(
                    "DELETE FROM onboarding_interactions WHERE user_id = $1", user_id
                )
            if restaurant_id is not None:
                await connection.execute(
                    "DELETE FROM employees WHERE restaurant_id = $1", restaurant_id
                )
                await connection.execute(
                    "DELETE FROM restaurants WHERE id = $1", restaurant_id
                )
            if user_id is not None:
                await connection.execute("DELETE FROM users WHERE id = $1", user_id)
            await connection.close()

    asyncio.run(scenario())
