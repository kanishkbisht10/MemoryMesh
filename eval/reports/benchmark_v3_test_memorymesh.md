# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy (95% CI) | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| memorymesh | benchmark_v3 | test | 188/200 (94.0%) [89.8–96.5%] | 97.7% | 2.5% | 87.1% | 0.856 | 0.993 | 99.3% | 464.87 |

## Category Breakdown: memorymesh (benchmark_v3/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 15/15 | 100.0% | 0 |
| dependency_constraint | 5/5 | 100.0% | 0 |
| distractors | 6/7 | 85.7% | 1 |
| equal_reliability_dispute | 4/4 | 100.0% | 0 |
| multi_claim | 9/9 | 100.0% | 0 |
| multi_update_chain | 1/3 | 33.3% | 1 |
| near_duplicate_entities | 12/12 | 100.0% | 0 |
| out_of_order | 3/3 | 100.0% | 0 |
| paraphrased_entities | 18/21 | 85.7% | 1 |
| reliability_conflict | 8/9 | 88.9% | 0 |
| simple_update | 12/14 | 85.7% | 1 |
| stress_scale | 39/40 | 97.5% | 0 |
| time_travel | 20/22 | 90.9% | 1 |
| unanswerable_disputed | 29/29 | 100.0% | 0 |
| unit_format_variants | 7/7 | 100.0% | 0 |
