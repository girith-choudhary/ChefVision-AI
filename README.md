# ChefVision AI

*An intelligent back-of-house platform that transforms messy restaurant invoices and delivery slips into clean, automated inventory intelligence.*

---

## Abstract

Restaurants make critical inventory decisions every day—balancing what to buy, how much food to prepare, and what to keep in stock against unpredictable demand. Most back-of-house operations still rely on physical invoices, delivery slips, and handwritten notes. Manually digitizing these documents is slow, error-prone, and complicated by inconsistent supplier naming conventions (e.g., “tomato”, “tomotoh”, or “Roma tomatoes”). As a result, kitchens frequently suffer from food waste due to over-ordering, or lost revenue from unexpected stockouts.

**ChefVision AI** solves this operational bottleneck. Managers take a photo of an invoice with a mobile device, and an OCR pipeline parses the vendor, date, totals, and line items. A dedicated normalization microservice then maps noisy ingredient names to a canonical catalog using MiniLM sentence embeddings, vector similarity search in PostgreSQL (`pgvector`), and a hybrid scoring model that balances semantics, spelling similarity, and token overlap. High-confidence items immediately update the live inventory ledger, while uncertain items are flagged for human review. When managers plan catering events and select recipes with target serving counts, the system automatically calculates ingredient depletion and generates a shortage-based reorder list.

In benchmark tests on **1,000 synthetic invoices comprising 10,511 line items**, the containerized pipeline achieved a **100% completion rate with zero unhandled errors** and an **86.5% canonical ingredient match rate**.

---

## System Architecture

ChefVision AI is built as a modular microservices architecture orchestrated via Docker Compose:

```text
                      ┌─────────────────────────┐
                      │   React / Vite Web UI   │
                      │  (Port 5173 / Mobile)   │
                      └────────────┬────────────┘
                                   │
              1. Photo Upload      │      3. Confirmed JSON
                     ┌─────────────┴─────────────┐
                     ▼                           ▼
        ┌─────────────────────────┐ ┌─────────────────────────┐
        │   FastAPI OCR Service   │ │    Express / Node API   │
        │  (OpenCV + Tesseract)   │ │  (Auth, Tenancy, Jobs)  │
        └────────────┬────────────┘ └────────────┬────────────┘
                     │                           │
           2. Line items + Flags                 │ Enqueue Job
                     └─────────────┐             ▼
                                   │ ┌─────────────────────────┐
                                   │ │       Redis Queue       │
                                   │ └───────────┬─────────────┘
                                   │             │
                                   ▼             ▼
                             ┌─────────────────────────┐
                             │       Worker Task       │
                             └───────────┬─────────────┘
                                         │ Calls /normalize
                                         ▼
                             ┌─────────────────────────┐
                             │   Normalizer Service    │
                             │ (MiniLM ONNX + pgvector)│
                             └───────────┬─────────────┘
                                         │ Updates Ledger
                                         ▼
                             ┌─────────────────────────┐
                             │  PostgreSQL + pgvector  │
                             │   (Port 5432 / Neon)    │
                             └─────────────────────────┘
```

### Data Pipeline & Workflow

1. **Image Capture & OCR Extraction (`Ocr-Model-1/`)**:
   * Preprocesses invoice photos using OpenCV (grayscale conversion, cubic scaling, Gaussian blur, and OTSU binarization).
   * Runs Tesseract OCR (`--psm 6`) and reconstructs line geometry.
   * Extracts vendor names, invoice dates, totals, and line items (quantities, units, unit prices) with heuristic confidence flags.
2. **Human-in-the-Loop Review**:
   * The manager reviews the extracted receipt in the UI and corrects any flagged low-confidence fields before saving.
3. **Async Normalization Queue (`server/apps/api/`)**:
   * The Express API stores the receipt and enqueues a background processing job in Redis. Real-time updates are streamed to the frontend via Server-Sent Events (SSE).
4. **Hybrid Ingredient Normalization (`server/apps/normalizer/`)**:
   * **Step 1 (Alias Lookup):** Checks a persistent alias table for exact vendor-specific overrides.
   * **Step 2 (Vector Retrieval):** Generates 384-dimensional dense vectors using `@huggingface/transformers` (`all-MiniLM-L6-v2-ONNX`) and retrieves top candidates from PostgreSQL using cosine distance (`<=>`).
   * **Step 3 (Hybrid Scoring):** Blends semantic similarity, Jaro-Winkler string similarity, and token overlap into a single confidence score.
   * **Step 4 (Routing):**
     * **Auto-Commit:** Automatically maps to the catalog and increments current on-hand inventory.
     * **Needs Review:** Flagged for manual confirmation in the dashboard.
     * **New Ingredient:** Creates an inactive placeholder entry for admin cataloging.
5. **Recipe & Event-Driven Reordering**:
   * Recipes define per-serving ingredient quantities.
   * Upcoming catering events scale recipe requirements by guest count.
   * The planning engine aggregates total demand, compares it against the inventory ledger, and outputs an actionable shortage reorder list (exportable to CSV or Excel).

---

## Screenshots

### Dashboard
Overview of scanned receipts, monthly spend metrics, and pending review tasks.
![Dashboard](docs/screenshots/dashboard.png)

### Scan Receipt
Upload or capture an invoice photo; OCR extracts vendor, date, and line items with confidence badges.
![Scan Receipt](docs/screenshots/scan-receipt.png)

### Manual Entry
Fallback screen to enter vendor invoices, receipts, and line items manually.
![Manual Entry](docs/screenshots/manual-entry.png)

### Inventory Ledger
Real-time on-hand ingredient stock updated automatically from processed receipts, with Excel export.
![Inventory](docs/screenshots/inventory.png)

### Recipes
Custom restaurant recipes with per-serving ingredient quantities used for usage and costing calculations.
![Recipes](docs/screenshots/recipes.png)

### Events
Event-based demand planning for banquets, catering orders, and daily seatings.
![Events](docs/screenshots/events.png)

### Monthly View
Calendar visualization of scheduled events and weekly aggregated ingredient requirements.
![Monthly View](docs/screenshots/monthly-view.png)

### Check & Reorder
Live inventory matched against planned event needs, highlighting stockouts and generating reorder lists.
![Check & Reorder](docs/screenshots/check-reorder.png)

---

## Repository Structure

```text
ChefVision-AI/
├── frontend/               # React 19 + Vite frontend application
│   ├── src/pages/          # Scan, Inventory, Recipes, Events, Reorder, Dashboard
│   └── src/lib/            # API client, state management, shortage calculation
├── server/
│   ├── apps/api/           # Express REST API, auth (JWT/scrypt), Redis job queue
│   ├── apps/normalizer/    # ML normalization service (MiniLM ONNX + pgvector)
│   ├── infra/              # Docker Compose and cloud deployment configurations
│   ├── packages/shared/    # Shared TypeScript contracts, interfaces, and schemas
│   ├── sql/                # PostgreSQL schema migrations (pgvector, tables, seeds)
│   └── scripts/            # Database migration and evaluation scripts
├── Ocr-Model-1/            # FastAPI microservice running OpenCV & Tesseract OCR
├── product/                  # Product workspace
│   ├── web/                  #   Next.js app (UI prototype & design workspace)
│   └── server/               #   Spring Boot backend microservices (Java)
└── docs/screenshots/       # Application screenshots and demo assets
```

---

## Quick Start (Docker Compose)

### Prerequisites
* [Docker Desktop](https://www.docker.com/) (Compose v2)
* At least 4 GB of free RAM for running OCR and ONNX embedding models

### 1. Configure Environment
```bash
cp server/infra/.env.example server/infra/.env
```
Open `server/infra/.env` and ensure `JWT_SECRET` is set to a secure string of at least 32 characters:
```env
JWT_SECRET=replace-with-a-random-secret-key-at-least-32-chars
DATABASE_URL=postgresql://chefvision:chefvision@db:5432/chefvision
REDIS_URL=redis://redis:6379
NORMALIZER_URL=http://normalizer:4001
PORT=4000
```

### 2. Launch the Stack
```bash
docker compose -f server/infra/docker-compose.yml up --build
```
Compose will:
1. Start PostgreSQL 16 with the `pgvector` extension.
2. Execute all SQL migrations in order (`server/sql/`).
3. Start Redis, the Express API, the Normalizer service, the FastAPI OCR engine, and the React frontend.

### 3. Open the Application
Navigate to **[http://localhost:5173](http://localhost:5173)** in your browser.

**Development Seed Accounts:**
* **Restaurant Owner:** `owner@chefvision.test` (Password: `ChefVisionDemo!2026`)
* **Platform Admin:** `admin@chefvision.test` (Password: `ChefVisionDemo!2026`)

*(To connect to a managed cloud database like Neon instead of local PostgreSQL, set `DATABASE_URL` to your connection string and `DATABASE_SSL=require` in `server/infra/.env`).*

---

## Verification & Automated Tests

To run the complete test suite across all services:

```bash
# 1. Frontend tests & linting
cd frontend && npm ci && npm run lint && npm test && npm run build

# 2. Server API and Normalizer unit tests
cd ../server && npm ci && npm run build && npm test

# 3. OCR service test suite
cd ../Ocr-Model-1 && python3 -m unittest discover -p 'test_*.py'

# 4. Verify Docker Compose configuration
cd .. && JWT_SECRET=test-secret-at-least-32-characters-long docker compose -f server/infra/docker-compose.yml config --quiet
```

---

## Benchmark Results

The system was evaluated against a synthetic benchmark dataset designed to replicate real-world supplier invoice noise (scanner skew, OCR character confusion, merged words, and header artifacts):

* **Invoices Processed:** 1,000
* **Total Line Items:** 10,511
* **Completed Invoices:** 1,000 (100% completion, 0 unhandled failures)
* **Canonical Ingredient Match Rate:** **86.52%**
* **Routing Breakdown:**
  * Auto-committed: 9,338 items (88.8%)
  * Flagged for review: 978 items (9.3%)
  * New ingredient placeholders: 41 items (0.4%)

---

## Roadmap

- [ ] Upgrade Model 1 from Tesseract heuristics to Vision-Language / Document AI models (e.g., Donut or LayoutLMv3) for unstructured multi-column layouts.
- [ ] Integrate time-series demand forecasting (LightGBM / Prophet) based on historical sales and weather/holiday factors.
- [ ] Direct POS and vendor EDI integrations (Toast, Square, Sysco API).
---

## License

This project is licensed under the MIT License.
