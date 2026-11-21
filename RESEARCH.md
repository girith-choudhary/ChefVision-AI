# ChefVision AI: ML & Systems Architecture

This document outlines the machine learning pipeline, vector retrieval strategy, and evaluation benchmarks implemented in ChefVision AI.

---

## 1. Problem Definition: The Entity Resolution Challenge

Restaurant supply chain documents (invoices, delivery slips, receipts) present two distinct machine learning problems:

1. **Document Information Extraction:** Optical Character Recognition (OCR) must extract unstructured text into structured tuples: `(vendor, date, line_item, quantity, unit, price)`.
2. **Ingredient Entity Resolution:** Different suppliers use noisy, abbreviated, or misspelled descriptions for identical culinary items:
   * `"roma tomotoh 25#"` $\rightarrow$ `Tomato`
   * `"CHICKEN BRST 15 LB"` $\rightarrow$ `Chicken Breast`
   * `"EVOO 1GAL"` $\rightarrow$ `Olive Oil`

A purely keyword-based lookup fails due to typos, supplier abbreviations, and package sizing noise. A pure vector search can produce false positives on structurally similar ingredients (e.g., matching `"Garlic Powder"` to `"Onion Powder"`). ChefVision solves this using a **hybrid retrieval and scoring pipeline**.

---

## 2. ML & Data Pipeline Architecture

```text
[ Raw Invoice Image ]
        │
        ▼ (OpenCV Preprocessing: Otsu + Gaussian Blur)
[ Tesseract OCR Engine ]
        │
        ▼ (Spatial Geometric Line Reconstruction)
[ Line Items: Raw Text + Quantities ]
        │
        ▼ (Text Preprocessing & Regex Cleaning)
┌────────────────────────────────────────────────────────┐
│ Hybrid Resolution Pipeline                             │
│                                                        │
│  1. Exact Alias Lookup (O(1) table query)              │
│     └── Hit: Auto-commit with confidence = 1.0         │
│                                                        │
│  2. Dense Vector Retrieval                             │
│     └── Model: all-MiniLM-L6-v2 (ONNX Runtime)         │
│     └── Database: PostgreSQL + pgvector (Cosine <=> )  │
│     └── Output: Top-K candidate canonical items        │
│                                                        │
│  3. Multi-Feature Hybrid Scoring                       │
│     └── Semantic Cosine Similarity (w = 0.50)          │
│     └── Jaro-Winkler Character Distance (w = 0.30)     │
│     └── Jaccard Token Overlap (w = 0.20)               │
└──────────────────────────┬─────────────────────────────┘
                           │
                           ▼
┌────────────────────────────────────────────────────────┐
│ Confidence Decision Router                             │
│                                                        │
│  Score >= 0.88 ──► Auto-commit to Inventory Ledger     │
│  0.55 - 0.88   ──► Queue for Human-in-the-Loop Review  │
│  Score < 0.55  ──► Create Placeholder Ingredient Entry │
└────────────────────────────────────────────────────────┘
```

---

## 3. Implementation Details

### A. Computer Vision & OCR (`Ocr-Model-1/`)
* **Preprocessing:** Grayscale conversion, 1.5x cubic interpolation, Gaussian blur (`3x3`), and Otsu thresholding for binarization.
* **Extraction:** Tesseract OCR (`--oem 3 --psm 6`).
* **Line Reconstruction:** Words are clustered geometrically by `(page_num, block_num, par_num, line_num)` and sorted horizontally (`left`) and vertically (`top`) to reliably parse multi-column tables.

### B. Dense Embeddings & Vector Search (`server/apps/normalizer/`)
* **Embedding Model:** `onnx-community/all-MiniLM-L6-v2-ONNX` executed via `@huggingface/transformers` in Node.js (384-dimensional dense vectors, FP32, mean-pooled, and L2-normalized).
* **Vector Index:** PostgreSQL `pgvector` extension with an **IVFFlat** cosine distance index (`vector_cosine_ops`, `lists = 10`).
* **Fallback Mode:** Includes a deterministic bag-of-characters n-gram hashed embedding provider for lightweight in-memory testing.

### C. Hybrid Scoring Function
Each candidate retrieved from vector search is scored using a weighted combination of semantic and lexical features:

```text
Score = (0.50 × Semantic_Cosine) + (0.30 × Jaro_Winkler) + (0.20 × Token_Overlap)
```

* **Semantic Cosine:** Measures conceptual similarity between dense sentence embeddings.
* **Jaro-Winkler:** Penalizes spelling mistakes while rewarding matching prefixes (common in food abbreviations).
* **Token Overlap:** Evaluates shared bag-of-words tokens after unit stripping.
---

## 4. Systems Architecture

* **Decoupled Asynchronous Workers:** Uploads return immediately (`202 Accepted`). A background worker picks up jobs from a **Redis** queue to avoid blocking API threads during ONNX embedding inference.
* **Reactive UI Updates:** The web frontend subscribes to real-time status updates via **Server-Sent Events (SSE)**.
* **Multi-Tenant Scoping:** All invoices, inventory records, and recipes are strictly scoped by `restaurant_id` with role-based access control (`owner` vs `admin`).

---

## 5. Empirical Evaluation & Benchmark Results

The pipeline was benchmarked using an automated end-to-end evaluation harness (`server/scripts/run-fake-ocr-e2e.ts`) across **1,000 synthetic invoices** containing **10,511 line items** injected with realistic OCR noise (merged tokens, character confusion, split numbers, and column headers).

### Benchmark Metrics

| Metric | Result |
| :--- | :--- |
| **Total Invoices Evaluated** | 1,000 |
| **Completed with Zero Errors** | 1,000 (100%) |
| **Total Expected Line Items** | 10,511 |
| **Total Extracted Line Items** | 10,357 |
| **Exact Raw-Name Extraction Rate** | 82.92% |
| **Canonical Ingredient Match Accuracy** | **86.52%** |

### Decision Routing Breakdown

* **Auto-Committed:** 9,338 items (88.8%) — automatically updated stock.
* **Flagged for Review:** 978 items (9.3%) — safely routed to the manager.
* **New Ingredient Placeholders:** 41 items (0.4%) — flagged for cataloging.

---

## 6. Limitations & Future Research

1. **OCR Robustness:** Tesseract relies on clean contrast. Wrinkled, low-light, or skewed mobile camera photos will be evaluated against vision-language document models (such as LayoutLMv3 or Donut).
2. **Unit Conversion Edge Cases:** Units like `"bunch"`, `"case"`, or `"box"` vary across suppliers; learning supplier-specific weight mappings is a planned improvement.
3. **Time-Series Demand Forecasting:** Expanding the shortage engine from deterministic menu calculation to predictive models (LightGBM / Prophet) incorporating seasonal trends and foot traffic.
