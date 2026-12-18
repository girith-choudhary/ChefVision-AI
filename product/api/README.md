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

## Schema migrations

Schema changes live in `infra/sql/` as numbered SQL files and are applied by
`scripts/apply_migrations.py`, which records each file in the
`schema_migrations` table so re-runs are safe. Seed files are skipped unless
`--include-seed` is passed.

```bash
python scripts/apply_migrations.py             # apply pending migrations
python scripts/apply_migrations.py --baseline  # adopt an existing database once
python scripts/check_schema_drift.py           # ORM/migrations vs live schema
python scripts/audit_raw_sql.py                # raw SQL columns vs live schema
```

CI (`.github/workflows/api-schema.yml`) builds a fresh Postgres from the
migrations and fails on new drift or on raw SQL that references missing columns.

## Live segmentation

SAM 3.1 can segment camera frames for the restaurant or store room. The upload
endpoint accepts one JPEG, PNG, or WebP frame; the WebSocket endpoint accepts a
JSON configuration message followed by binary JPEG frames.

```bash
# One frame (send a data URL)
curl -X POST localhost:8000/assistant/sam3/frame \
  -H 'content-type: application/json' \
  -d '{"image":"data:image/jpeg;base64,...","prompt":"ingredient package"}'

# Continuous frames
# ws://localhost:8000/assistant/sam3/live
```

WebSocket clients send
`{"type":"start","prompt":"ingredient package","target_fps":3}`, then send
camera frames as binary bytes. The client may capture at 30 FPS; the server
retains only the latest frame and runs SAM 3 at the requested cadence, by
default 3 FPS and at most 5 FPS. It responds with `detections` containing
stable `track_id` values, boxes, confidence, latency, and an SVG mask path
with its mask origin and size.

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
