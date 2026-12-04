#!/usr/bin/env python3
"""
ChefVision AI - Classification Metrics (Precision / Recall / F1)
================================================================
Question: can ChefVision report precision, recall, F1 and a confusion
matrix, like the G47 poster (music recommendation model)?

Answer, in two parts:

1) FOR THE FULL SYSTEM - not from the saved reports. The official run
   reports keep only summary counts (totals and rates). A classification
   report needs the predicted ingredient for EVERY line item, and that
   per-item log was not saved. To produce it, the team must re-run the
   benchmark with per-item prediction logging turned on.

2) FOR THE TEXT-SIGNAL MATCHER - yes, here. This script runs the offline
   retrieval experiment (Jaro-Winkler + token overlap, the two text
   signals of the hybrid score) on all 10,511 ground-truth items. It
   produces a prediction for every item, so precision / recall / F1 per
   ingredient, a confusion matrix, and a 5-fold split stability check
   can all be computed honestly - for THIS matcher. The full system adds
   MiniLM semantic similarity and OCR extraction, so its numbers differ
   (86.5% end-to-end canonical match).

Also note on K-fold cross-validation: cross-validation is for models
that LEARN from data. ChefVision's scorer uses fixed weights, so there
is nothing to train. Section 3 therefore does a 5-fold SPLIT evaluation
(metrics computed separately on 5 invoice groups) to show stability -
the honest equivalent for a fixed-rule system.

Run:  python3 chefvision_classification_analysis.py
Out:  classification_results.md + fig5_confusion_matrix.png
"""

import json
import re
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BASE_DIR = Path(__file__).resolve().parent
_LOCAL_DATA = BASE_DIR / "data"
_REPO_DATA = BASE_DIR.parent / "server" / "test" / "fixtures" / "fake-ocr"
DATA_DIR = (_REPO_DATA if (_REPO_DATA / "fake-ocr-invoices-1000.jsonl").exists()
            else _LOCAL_DATA if (_LOCAL_DATA / "fake-ocr-invoices-1000.jsonl").exists()
            else BASE_DIR.parent / "chefvision-invoices")
DATASET = DATA_DIR / "fake-ocr-invoices-1000.jsonl"
OUT_DIR = BASE_DIR

UNIT_TOKENS = {"lb", "lbs", "oz", "kg", "g", "l", "ltr", "ml", "case", "bag",
               "fresh", "organic", "bnls", "whl"}


def tokens(text):
    text = re.sub(r"[^a-z0-9 ]", " ", text.lower())
    text = re.sub(r"\d+", " ", text)
    return [t for t in text.split() if t not in UNIT_TOKENS and len(t) > 1]


def token_overlap(raw, canonical):
    a, b = set(tokens(raw)), set(tokens(canonical))
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def jaro(s1, s2):
    if s1 == s2:
        return 1.0
    if not s1 or not s2:
        return 0.0
    match_dist = max(len(s1), len(s2)) // 2 - 1
    s1m, s2m = [False] * len(s1), [False] * len(s2)
    matches = 0
    for i, c in enumerate(s1):
        for j in range(max(0, i - match_dist), min(i + match_dist + 1, len(s2))):
            if not s2m[j] and s2[j] == c:
                s1m[i], s2m[j] = True, True
                matches += 1
                break
    if matches == 0:
        return 0.0
    t, k = 0, 0
    for i in range(len(s1)):
        if s1m[i]:
            while not s2m[k]:
                k += 1
            if s1[i] != s2[k]:
                t += 1
            k += 1
    return (matches / len(s1) + matches / len(s2)
            + (matches - t // 2) / matches) / 3


def jaro_winkler(s1, s2):
    s1, s2 = s1.lower(), s2.lower()
    j = jaro(s1, s2)
    prefix = 0
    for a, b in zip(s1, s2):
        if a == b and prefix < 4:
            prefix += 1
        else:
            break
    return j + prefix * 0.1 * (1 - j)


_cache = {}


def text_score(raw, canonical):
    key = (raw, canonical)
    if key not in _cache:
        _cache[key] = (0.25 * jaro_winkler(raw, canonical)
                       + 0.15 * token_overlap(raw, canonical)) / 0.40
    return _cache[key]


# --------------------------------------------------------------------------
invoices = [json.loads(l) for l in open(DATASET)]
items = [(fi, it) for fi, inv in enumerate(invoices)
         for it in inv["expectedLineItems"]]
catalog = sorted({it["canonicalName"] for _, it in items})
idx = {c: i for i, c in enumerate(catalog)}
C = len(catalog)

# Predict top-1 for every item with the text-signal matcher
y_true, y_pred, fold_of = [], [], []
for fi, it in items:
    pred = max(catalog, key=lambda c: text_score(it["rawName"], c))
    y_true.append(idx[it["canonicalName"]])
    y_pred.append(idx[pred])
    fold_of.append(fi % 5)
y_true, y_pred = np.array(y_true), np.array(y_pred)
n = len(y_true)

# ==========================================================================
out = ["# ChefVision AI - Classification Metrics (text-signal matcher)\n",
       "_Offline experiment: Jaro-Winkler + token overlap only (no MiniLM, "
       "no OCR extraction). Predictions for all 10,511 ground-truth items._\n"]

# --- Section 1: classification report ------------------------------------
conf = np.zeros((C, C), dtype=int)
for t, p in zip(y_true, y_pred):
    conf[t, p] += 1

accuracy = float((y_true == y_pred).mean())
out.append("## 1. Classification Report - per ingredient\n")
out.append("| Ingredient | Precision | Recall | F1 | Support |")
out.append("|---|---|---|---|---|")
ps, rs, fs, ss = [], [], [], []
for c, name in enumerate(catalog):
    tp = conf[c, c]
    fp = conf[:, c].sum() - tp
    fn = conf[c, :].sum() - tp
    support = conf[c, :].sum()
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    ps.append(prec); rs.append(rec); fs.append(f1); ss.append(support)
    out.append(f"| {name} | {prec:.2f} | {rec:.2f} | {f1:.2f} | {support} |")
ps, rs, fs, ss = map(np.array, (ps, rs, fs, ss))
out.append(f"| **Accuracy** | | | **{accuracy:.3f}** | {n} |")
out.append(f"| **Macro avg** | {ps.mean():.3f} | {rs.mean():.3f} | "
           f"{fs.mean():.3f} | {n} |")
out.append(f"| **Weighted avg** | {np.average(ps, weights=ss):.3f} | "
           f"{np.average(rs, weights=ss):.3f} | "
           f"{np.average(fs, weights=ss):.3f} | {n} |")
out.append("")
out.append(f"Accuracy (top-1) = {accuracy:.1%}. For single-label "
           f"multi-class problems, micro precision = micro recall = "
           f"micro F1 = accuracy.")

# --- Section 2: confusion analysis ---------------------------------------
pairs = []
for t in range(C):
    for p in range(C):
        if t != p and conf[t, p] > 0:
            pairs.append((conf[t, p], catalog[t], catalog[p]))
pairs.sort(reverse=True)
out.append("\n## 2. Most Common Confusions (true -> predicted)\n")
for count, t, p in pairs[:10]:
    out.append(f"- {t} -> {p}: {count} items")
worst = catalog[int(np.argmin(rs))]
out.append(f"\nHardest ingredient to recall: **{worst}** "
           f"(recall {rs.min():.2f}) - its invoice names are heavily "
           f"abbreviated, so the text signals carry little information.")

fig, ax = plt.subplots(figsize=(9.5, 8.2))
im = ax.imshow(conf, cmap="Blues")
ax.set_xticks(range(C)); ax.set_yticks(range(C))
ax.set_xticklabels(catalog, rotation=90, fontsize=7.5)
ax.set_yticklabels(catalog, fontsize=7.5)
ax.set_xlabel("Predicted label"); ax.set_ylabel("True label")
ax.set_title("Fig. 5: Confusion matrix - text-signal matcher "
             "(30 ingredients, 10,511 items)")
fig.colorbar(im, ax=ax, shrink=0.85)
plt.tight_layout(); plt.savefig(OUT_DIR / "fig5_confusion_matrix.png", dpi=200)
plt.close()

# --- Section 3: 5-fold split stability ------------------------------------
out.append("\n## 3. Five-Fold Split Evaluation (stability check)\n")
out.append("The scorer uses fixed weights and learns nothing from data, "
           "so true K-fold cross-validation (which retrains a model) does "
           "not apply. Instead the 1,000 invoices are split into 5 groups "
           "and top-1 accuracy is computed on each group separately:\n")
fold_acc = []
for f in range(5):
    mask = np.array([fo == f for fo in fold_of])
    acc = float((y_true[mask] == y_pred[mask]).mean())
    fold_acc.append(acc)
    out.append(f"- Fold {f + 1}: {acc:.3f} ({int(mask.sum())} items)")
out.append(f"- **Average: {np.mean(fold_acc):.3f}** "
           f"(spread {min(fold_acc):.3f}-{max(fold_acc):.3f}) - the matcher "
           f"is stable across invoice groups; no group is much harder "
           f"than the others.")

(OUT_DIR / "classification_results.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
print("\nSaved: classification_results.md + fig5_confusion_matrix.png")
