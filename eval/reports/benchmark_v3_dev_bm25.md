# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy (95% CI) | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| bm25 | benchmark_v3 | dev | 77/200 (38.5%) [32.0–45.4%] | 0.0% | 29.0% | 79.2% | 0.581 | 0.000 | 0.0% | 0.21 |

## Category Breakdown: bm25 (benchmark_v3/dev)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 6/13 | 46.2% | 7 |
| dependency_constraint | 6/13 | 46.2% | 2 |
| distractors | 6/12 | 50.0% | 5 |
| equal_reliability_dispute | 0/11 | 0.0% | 0 |
| multi_claim | 5/14 | 35.7% | 7 |
| multi_update_chain | 0/11 | 0.0% | 8 |
| near_duplicate_entities | 9/13 | 69.2% | 4 |
| out_of_order | 3/11 | 27.3% | 2 |
| paraphrased_entities | 4/12 | 33.3% | 4 |
| reliability_conflict | 9/12 | 75.0% | 1 |
| simple_update | 2/12 | 16.7% | 6 |
| stress_scale | 14/25 | 56.0% | 5 |
| time_travel | 6/14 | 42.9% | 7 |
| unanswerable_disputed | 0/14 | 0.0% | 0 |
| unit_format_variants | 7/13 | 53.8% | 0 |
