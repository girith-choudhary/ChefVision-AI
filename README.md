# ChefVision AI

AI back-of-house platform for restaurants. A tool-calling assistant answers questions
over live restaurant data, document pipelines turn invoices and menus into structured
records, and a background agent runtime runs work on schedules and events.

**Stack:** Next.js 15 · React 19 · Tailwind CSS v4 · FastAPI · PostgreSQL 18 (Neon, row-level security) · Temporal · Redis · RabbitMQ · Docker Compose

## What it does

- **AskCarmel assistant** — streaming chat that selects and runs backend tools, then
  renders a validated chart/table UI node when the answer is inherently visual.
- **Menu and invoice ingestion** — menu photos, invoice and purchase-order uploads are
  parsed and extracted into recipes, ingredients, prices, suppliers, line items, and stock.
- **Operations** — inventory counts, par levels, checklists, equipment, menu costing,
  food-cost and margin reports, schedules, announcements.
- **Background agents** — versioned JSON specs triggered by chat, schedule, or domain
  events, executed on Temporal with Redis/RabbitMQ fallbacks.

## AI engineering

### RAG — retrieval-augmented generation over restaurant data

- Answers that need data go through retrieval, not model memory: the model picks the
  relevant tools, the backend executes them inside the caller's tenant-scoped Postgres
  session, and the results are assembled into the answer.
- The tool catalog is 169 FastAPI endpoints annotated with `@ai_tool`, auto-discovered
  from the routers. Tools are filtered per workspace page so the model only sees what
  the screen in view can do.
- Retrieval is typed and grounded: schema search (`search_database_tables`), column
  inspection, paginated row reads, and domain tools across inventory, menu, accounting,
  forecasting, timesheets, and traces.
- Document-grounded extraction: Reducto parses uploaded menus and invoices, an LLM
  classifies and extracts fields, and the structured result is persisted and retrievable
  by later queries.
- Every retrieval call is traced as a span (`llm`, `tool`, `retrieval`, `guardrail`, …)
  with model, tokens, cost, and latency.
- Retrieval is tool-based over Postgres today; an embedding index plugs in behind the
  same tool interface without touching the chat loop.

**Planned — retrieval layer (not in the repo yet):**

- Chunking: structure-aware chunks per document (menu sections, invoice line groups),
  metadata carried per chunk (restaurant, document type, source id, page), token-bounded
  with overlap.
- Retrieval: hybrid dense (pgvector) + Postgres full-text search, fused and reranked,
  top-k chunks injected as context with citations back to the source row/document.
- Evaluation: golden question set with retrieval precision@k and answer-faithfulness
  scores written to `ai_scores`.

### Agents

- `AgentSpec` JSON is versioned per agent name; old versions stay immutable.
- Steps: `tool.call`, `llm.prompt` (JSON-schema-validated output), `condition`,
  `foreach`, `transform`, `notify`, `emit.event`, `output`.
- Triggers: chat, schedule (`daily_at` or interval), event (`event_type`).
- Temporal is the durable executor; Redis Streams is the fallback queue and live
  progress channel; RabbitMQ fans out domain events.
- Runs and per-step state are stored in Postgres. The assistant can create, version,
  and trigger agents through the same tool registry (`create_agent_spec`,
  `update_agent_spec`, `trigger_background_agent`).

### Tool calling and structured generation

- `@ai_tool` decorator turns ordinary FastAPI routes into LLM tool schemas — the UI
  and the model share one API surface.
- Chat streams over SSE (`delta` chunks, tool-call steps, final result).
- `llm.prompt` steps and generated UI nodes are validated against fixed schemas:
  capability whitelist, max 12 rows, keys must exist in the tool output, numeric value
  key required for charts. Generated rows must come from tool results, not invention.
- Model routing per task: Meta Model API for chat generation, SubQ for decisions and
  classification, Reducto for document parsing, Deepgram for speech, SAM 3.1 for vision.

### Document AI

- Upload → Neon object storage (S3-compatible, presigned URLs) → Reducto parse → LLM
  classification and field extraction → normalized rows.
- Menus become recipes, ingredients, and prices; invoices become invoices, line items,
  suppliers, and inventory items.
- Streaming ingestion emits per-step spans and progress events.

### Vision and voice

- SAM 3.1 live segmentation over WebSocket: latest-frame-wins, 3 FPS default (max 5),
  stable track IDs, boxes, confidence, SVG masks.
- Voice assistant over WebSocket: Deepgram streaming STT (nova-3) and TTS (flux).

### Observability and evaluation

- Postgres tables for conversations, messages, artifacts, traces, spans, and scores
  (`ai_scores` with `user` / `system` / `evaluator` sources).
- Spans capture model, provider, prompt/completion/total tokens, cost in USD, latency,
  and first-token latency.
- Uptime, latency history, and incidents are computed from traces and exposed in the
  Data workspace and as tools the assistant can query.

## Multi-tenant security

- Row-level security on every table that carries `restaurant_id` (64 of 70 public
  tables; the rest are global catalogs, auth state, and migration bookkeeping).
- The API connects as `chefvision_app`, a role without `SUPERUSER` or `BYPASSRLS`.
  Cross-tenant reads fail in the database, including the read-only DB explorer.
  `app.bypass_rls` is ignored unless the connecting role is privileged.
- Pre-tenant work (signup, login, public restaurant list, RBAC bootstrap, scheduled
  scans) goes through narrow `SECURITY DEFINER` functions.
- Startup fails if `DATABASE_URL` is privileged.
- Auth: JWT (shared secret or JWKS), RBAC roles and permissions, membership context
  resolved in one query. Signup creates an empty restaurant shell immediately;
  onboarding stores each step's raw response in `onboarding_interactions`.

## Architecture

```
product/web        Next.js App Router (React 19, Tailwind v4, motion, d3 charts)
product/api        FastAPI modular monolith
  app/core/        config, auth, DB session, request context
  app/services/    15 services, each with its own router, service layer, models, tables
      assistant    chat, tool registry, generative UI, voice, SAM 3.1
      agents       AgentSpec, Temporal / Redis / RabbitMQ runtime
      menu         uploads → object storage → Reducto → LLM → recipes
      accounting   invoices, suppliers, purchase orders, price history
      inventory    stock, counts, par levels, checklists, equipment
      forecasting  food cost, labor, sales mix, dish margin reports
      timesheet    schedules, shifts, announcements
      access/auth  RBAC, memberships, tenant context
      data/traces  DB explorer, traces, uptime, connectors
  infra/sql/       28 numbered migrations
```

Services do not import each other's internals; shared code stays in `app/core`.

## Run locally

```bash
# web
cd product/web && npm install && npm run dev

# api
cd product/api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # DATABASE_URL, DATABASE_ADMIN_URL, model API keys
python scripts/setup_runtime_role.py
python scripts/apply_migrations.py
uvicorn app.main:app --reload
```

From the repo root: `npm run dev`, `npm run build`. On Neon: `neon deploy`, then
`neon env pull --role-name chefvision_app`.

## Tests and checks

```bash
cd product/api
pytest                          # 110 collected: tenant isolation, auth/RBAC, agent specs, tools, uploads, traces
python scripts/check_schema_drift.py
python scripts/audit_raw_sql.py
```

## Status

- Working end to end: auth and onboarding, tenant isolation, assistant and tool
  registry, menu upload pipeline, agent runtime, traces.
- Next: embedding-based retrieval over documents and history (pgvector, hybrid search,
  rerank), an offline eval suite with scored traces, and a hosted demo.
