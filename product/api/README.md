# ChefVision API — modular monolith (FastAPI)

One process, microservice-style isolation. Every folder under
`app/services/` is a service boundary: its own router, service layer,
models, and tables. Services never import each other's internals —
they talk through their service functions or the (future) event bus.
That makes splitting any service out into its own deployment a
mechanical change, not a rewrite.

## Run

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # set DATABASE_URL (Neon pooled URL)
uvicorn app.main:app --reload
```

Docs at http://localhost:8000/docs · Health at /health

## Services

| Prefix       | Service    | Owns                                    |
| ------------ | ---------- | --------------------------------------- |
| /inventory   | inventory  | items, par levels, stock movements      |
| /data        | data       | read-only DB explorer for the Data tab  |
| /assistant   | assistant  | AskCarmel: tools + render_ui trees      |
| /accounting  | accounting | invoices, purchases, labor (planned)    |
| /menu        | menu       | recipes, items, costing (planned)       |
| /forecasting | forecasting| demand + financial forecasts (planned)  |
| /timesheet   | timesheet  | clock, schedule (planned)               |
| /agents      | agents     | background jobs, schedules, event agents |

## Background agents

The `/agents` service stores versioned `AgentSpec` JSON definitions. A spec
declares its triggers, input/output schemas, and steps (`tool.call`,
`llm.prompt`, conditions, loops, notifications, events, and output). Runs are
recorded in Postgres. Temporal is the primary durable executor, Redis Streams
is the fallback queue and live progress channel, and RabbitMQ fans out domain
events.

Create an agent with `POST /agents`; create a new immutable version with
`PUT /agents/{name}/spec`. Assistant tools include `create_agent_spec`,
`update_agent_spec`, `trigger_background_agent`, and run inspection.

```bash
docker compose up postgres redis rabbitmq temporal temporal-ui gateway
curl -X POST localhost:8000/agents/system.health_check/trigger \
  -H 'content-type: application/json' -d '{"payload":{"hello":"world"}}'
```

## Isolation rules

1. A service's `models.py` is the only place its tables are defined.
2. Cross-service reads go through the owning service's functions — no
   JOINs across boundaries, no foreign keys between services.
3. `app/core/` is the shared kernel: config, DB session, auth. Keep it
   small; anything domain-specific belongs to a service.
4. Splitting a service out later = move its folder, give it its own
   database, replace in-process calls with HTTP — nothing else.
