# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy (95% CI) | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| bm25 | benchmark_v3 | test | 75/200 (37.5%) [31.1–44.4%] | 0.0% | 22.0% | 84.0% | 0.619 | 0.000 | 0.0% | 0.18 |

## Category Breakdown: bm25 (benchmark_v3/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 4/15 | 26.7% | 7 |
| dependency_constraint | 3/5 | 60.0% | 1 |
| distractors | 4/7 | 57.1% | 3 |
| equal_reliability_dispute | 0/4 | 0.0% | 0 |
| multi_claim | 4/9 | 44.4% | 1 |
| multi_update_chain | 0/3 | 0.0% | 2 |
| near_duplicate_entities | 7/12 | 58.3% | 5 |
| out_of_order | 2/3 | 66.7% | 0 |
| paraphrased_entities | 8/21 | 38.1% | 6 |
| reliability_conflict | 2/9 | 22.2% | 4 |
| simple_update | 5/14 | 35.7% | 6 |
| stress_scale | 19/40 | 47.5% | 6 |
| time_travel | 14/22 | 63.6% | 3 |
| unanswerable_disputed | 0/29 | 0.0% | 0 |
| unit_format_variants | 3/7 | 42.9% | 0 |
