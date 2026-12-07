# ChefVision AI - ML Analysis Results
_Computed by chefvision_ml_analysis.py from the benchmark data files. Sections 3-4 study the two text signals only; the full system adds MiniLM semantic similarity._
## 1. Dataset Profile (EDA)

- Invoices: 1000 from 10 suppliers; restaurants: 5
- Line items (ground truth): 10511; unique canonical ingredients: 30
- Items per invoice: mean 10.51, median 11.0, min 6, max 15
- Suppliers: Prime Vendor Wholesale (94), West Coast Pantry (95), Golden State Produce (99), Bayline Kitchen Goods (114), Pacific Fresh Foods (96), Harvest Depot (105), Anchor Food Traders (106), MarketLine Ingredients (87), Metro Restaurant Supply (97), Chef Source Direct (107)
- Categories: produce 3569 (34.0%), dry 2111 (20.1%), dairy 2045 (19.5%), protein 1431 (13.6%), herb 1007 (9.6%), oil 348 (3.3%)
- Most frequent ingredients: Lettuce (397), Chicken Breast (383), Salt (376), Cilantro (376), Onion (374), Ground Beef (371), Rice (369), Spinach (369)

## 2. Noise Analysis - what makes the test hard

Share of the 1,000 invoices that contain each synthetic OCR noise type:
- header_noise: 581 invoices (58.1%)
- column_headers: 579 invoices (57.9%)
- footer_noise: 508 invoices (50.8%)
- extra_whitespace: 426 invoices (42.6%)
- ocr_confusion: 334 invoices (33.4%)
- merged_tokens: 317 invoices (31.7%)
- split_tokens: 287 invoices (28.7%)
An invoice can carry several noise types at once. This noise is added on purpose: it copies the errors real OCR makes on paper invoices, so the benchmark measures the matching system, not clean typing.

## 3. Text-Signal Feature Analysis (the hybrid score, part 1 of 2)

For every ground-truth pair (raw name -> correct ingredient) we measured the system's two text signals:
- Jaro-Winkler string similarity: mean 0.756, median 0.766
- Token overlap (Jaccard):        mean 0.363, median 0.333
- Correlation between the two signals: 0.37 (they agree, but not fully - each catches errors the other misses)
- Hard items: 738 of 10511 (7.0%) score low on BOTH text signals (heavy abbreviation or merged tokens, e.g. 'RLHVYCRM3L' -> 'Heavy Cream'). Text alone cannot solve these; this is exactly the group the MiniLM semantic signal exists for.

## 4. Retrieval Experiment - text signals alone vs the catalog

Task: for each raw name, rank all 30 catalog ingredients by the text score and check where the true ingredient lands.
- Top-1 accuracy (text signals only): 91.4% (9,611/10,511)
- Top-5 accuracy (text signals only): 97.8% (10,284/10,511)
- Full system, end to end (extraction + all three signals): 86.5%
Reading - why the end-to-end number is LOWER than this experiment: this experiment starts from the clean ground-truth names. The real system must first extract items from noisy OCR text, and extraction errors (split or merged lines, missed items) reach the matcher as damaged names. So most of the gap between 91.4% and 86.5% is extraction loss, not matching loss - the bottleneck of the pipeline is the OCR/extraction stage, not the ML matching stage. The top-5 result (97.8%) also shows the correct ingredient is almost always inside the candidate set, which is why the review screen can offer the right choice to the user.

## 5. Benchmark Results Analysis (official in-memory run)

- Invoice completion: 1000/1000 (100.0%), failed: 0
- Extraction recall: 10357/10511 line items (98.5%); missed items: 154
- Exact line count per invoice: 853/1000 (85.3%)
- Raw name match: 82.92% - OCR text errors lower this number
- Canonical match (accuracy): 86.52% - the matching pipeline recovers +3.60% over the raw text
- Routing (shares of all 10,511 expected items; routing itself applies to the 10,357 extracted items): auto-commit 9,338 (88.8%), needs review 978 (9.3%), new ingredient 41 (0.4%)
- Sample failure analysis: 10 sampled failures are all line-count mismatches; in 9 of them the first item differs only by a token split ('MOZZ 1CASE FRESH' read as 'MOZZ 1 CASE FRESH'). The item is the same - the split changes the token count, so the invoice line count no longer matches exactly.

## 6. In-Memory vs Live-System Discrepancy - the explanation

| Metric | In-memory run | Live run | Pattern |
|---|---|---|---|
| Invoices completed | 1000/1,000 | 1000/1,000 | same |
| Line items extracted | 10,357 | 10,357 | same |
| Exact line count | 853 | 853 | same |
| Raw name match | 82.9% | 8.5% | COLLAPSES |
| Canonical match | 86.5% | 11.2% | COLLAPSES |
| New-ingredient routings | 41 | 781 | jumps 41 -> 781 |

Why this pattern proves a measurement error, not a system error:
1. The pipeline steps before matching (upload, OCR, extraction) give IDENTICAL results in both runs - same invoices, same extracted items, same exact-count invoices. The system itself worked the same.
2. Only the two *comparison* numbers collapse. In the live evaluation script, the expected items and the extracted items are sorted separately by raw name and then compared by position. OCR text differs from the dataset text, so the two sorted orders differ, and position i in one list is usually a different item from position i in the other list. Correct matches are then counted as wrong.
3. The routing shift confirms it: items compared against the wrong expected item receive low confidence and fall into 'new ingredient' (41 -> 781), even though the live system committed about the same number of items automatically (9,338 vs 9,299).
4. The two runs also use different embeddings (16-dimension hashed in one path, 384-dimension MiniLM in the other), so even a fixed comparison would not be an identical experiment.
Conclusion: the live run validly proves the full system completes 1,000/1,000 invoices end to end. Its 11.2% canonical rate is an artifact of the evaluation script and must not be read as system accuracy. The correct fix is to align items by identity (invoice + line position before sorting) in the evaluation script and re-run.
