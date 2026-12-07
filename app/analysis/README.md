# ChefVision AI — Benchmark Analysis

Offline analysis of the synthetic OCR benchmark, prepared for the final
project report (Chapter 6, "Classification Analysis of the Text Signals").
Everything here is computed from the recorded benchmark files; no number
is estimated by hand.

## Inputs

The scripts read the benchmark files that already live in this repository:

- `server/test/fixtures/fake-ocr/fake-ocr-invoices-1000.jsonl` — 1,000
  synthetic OCR-text invoices, 10,511 line items, ground-truth canonical
  ingredient per item
- `server/test/fixtures/fake-ocr/fake-ocr-e2e-report.json` — in-memory run
- `server/test/fixtures/fake-ocr/fake-ocr-live-api-report.json` — live run

## Scripts

| Script | What it does | Output |
| --- | --- | --- |
| `chefvision_ml_analysis.py` | Dataset profile, noise analysis, text-signal feature analysis (Jaro-Winkler vs. token overlap), benchmark and routing results, in-memory vs. live discrepancy check | `analysis_results.md`, `figures/fig1`–`fig4` |
| `chefvision_classification_analysis.py` | Per-ingredient classification report for the text-signal matcher (precision / recall / F1 for all 30 ingredients), confusion matrix, top confusions, five-fold split stability check | `classification_results.md`, `figures/fig5_confusion_matrix.png` |

## How to run

```bash
pip install numpy matplotlib
python3 analysis/chefvision_ml_analysis.py
python3 analysis/chefvision_classification_analysis.py
```

Outputs are written next to the scripts.

## Key results

- In-memory integration run: 10,357 of 10,511 line items extracted
  (98.5%); canonical match rate 86.52% (closed-set: aliases are seeded
  from the same dataset).
- Text signals alone (Jaro-Winkler + token overlap, system weights
  renormalized) rank the correct ingredient first for 91.44% of items
  and inside the top five for 97.84%. Macro precision / recall / F1:
  0.920 / 0.914 / 0.915.
- Conclusion: the bottleneck of the pipeline is extraction from noisy
  OCR text, not matching.

## Scope note

The classification experiment uses only the two text signals. It excludes
the MiniLM semantic signal and the OCR extraction stage, so it describes
the text components of the matcher — it is not an end-to-end accuracy
measurement. A full-pipeline per-ingredient report requires per-item
prediction logging, which the current benchmark does not save.
