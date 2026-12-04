# ChefVision AI - Classification Metrics (text-signal matcher)

_Offline experiment: Jaro-Winkler + token overlap only (no MiniLM, no OCR extraction). Predictions for all 10,511 ground-truth items._

## 1. Classification Report - per ingredient

| Ingredient | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| Basil | 0.95 | 0.89 | 0.92 | 335 |
| Bell Pepper | 0.93 | 0.84 | 0.88 | 347 |
| Black Pepper | 0.87 | 0.92 | 0.90 | 334 |
| Butter | 0.95 | 0.90 | 0.93 | 361 |
| Carrot | 0.96 | 0.90 | 0.93 | 364 |
| Celery | 0.98 | 0.93 | 0.95 | 359 |
| Cheddar Cheese | 0.96 | 0.94 | 0.95 | 333 |
| Chicken Breast | 0.79 | 0.98 | 0.88 | 383 |
| Cilantro | 0.98 | 0.95 | 0.96 | 376 |
| Egg | 0.96 | 0.93 | 0.95 | 342 |
| Flour | 0.98 | 0.90 | 0.94 | 350 |
| Garlic | 0.84 | 0.95 | 0.89 | 332 |
| Ground Beef | 0.95 | 0.90 | 0.92 | 371 |
| Heavy Cream | 0.82 | 0.84 | 0.83 | 339 |
| Lettuce | 0.97 | 0.87 | 0.92 | 397 |
| Milk | 0.99 | 0.93 | 0.96 | 338 |
| Mozzarella | 0.99 | 0.93 | 0.96 | 332 |
| Mushroom | 0.89 | 0.89 | 0.89 | 328 |
| Olive Oil | 0.91 | 0.76 | 0.83 | 348 |
| Onion | 0.97 | 0.99 | 0.98 | 374 |
| Parsley | 0.84 | 0.96 | 0.89 | 296 |
| Pasta | 0.96 | 0.89 | 0.92 | 350 |
| Potato | 0.89 | 0.98 | 0.93 | 367 |
| Rice | 0.83 | 0.91 | 0.87 | 369 |
| Salmon | 0.88 | 0.94 | 0.91 | 317 |
| Salt | 0.76 | 0.95 | 0.85 | 376 |
| Shrimp | 0.90 | 0.99 | 0.94 | 360 |
| Spinach | 0.98 | 0.95 | 0.97 | 369 |
| Sugar | 0.91 | 0.86 | 0.88 | 332 |
| Tomato | 1.00 | 0.84 | 0.91 | 332 |
| **Accuracy** | | | **0.914** | 10511 |
| **Macro avg** | 0.920 | 0.914 | 0.915 | 10511 |
| **Weighted avg** | 0.920 | 0.914 | 0.915 | 10511 |

Accuracy (top-1) = 91.4%. For single-label multi-class problems, micro precision = micro recall = micro F1 = accuracy.

## 2. Most Common Confusions (true -> predicted)

- Olive Oil -> Heavy Cream: 51 items
- Bell Pepper -> Black Pepper: 45 items
- Tomato -> Mushroom: 37 items
- Heavy Cream -> Shrimp: 33 items
- Sugar -> Garlic: 18 items
- Pasta -> Potato: 18 items
- Black Pepper -> Bell Pepper: 17 items
- Pasta -> Salt: 16 items
- Olive Oil -> Potato: 16 items
- Mushroom -> Butter: 16 items

Hardest ingredient to recall: **Olive Oil** (recall 0.76) - its invoice names are heavily abbreviated, so the text signals carry little information.

## 3. Five-Fold Split Evaluation (stability check)

The scorer uses fixed weights and learns nothing from data, so true K-fold cross-validation (which retrains a model) does not apply. Instead the 1,000 invoices are split into 5 groups and top-1 accuracy is computed on each group separately:

- Fold 1: 0.911 (2086 items)
- Fold 2: 0.909 (2064 items)
- Fold 3: 0.919 (2112 items)
- Fold 4: 0.912 (2094 items)
- Fold 5: 0.920 (2155 items)
- **Average: 0.914** (spread 0.909-0.920) - the matcher is stable across invoice groups; no group is much harder than the others.
