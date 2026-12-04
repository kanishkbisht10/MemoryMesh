# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| memorymesh | benchmark_v2 | dev | 69/70 (98.6%) | 100.0% | 0.0% | 90.8% | 0.888 | 0.907 | 100.0% | 330.34 |

## Category Breakdown: memorymesh (benchmark_v2/dev)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 5/5 | 100.0% | 0 |
| dependency_constraint | 5/5 | 100.0% | 0 |
| distractors | 5/5 | 100.0% | 0 |
| equal_reliability_dispute | 5/5 | 100.0% | 0 |
| multi_claim | 5/5 | 100.0% | 0 |
| multi_update_chain | 5/5 | 100.0% | 0 |
| near_duplicate_entities | 5/5 | 100.0% | 0 |
| out_of_order | 4/5 | 80.0% | 0 |
| paraphrased_entities | 5/5 | 100.0% | 0 |
| reliability_conflict | 5/5 | 100.0% | 0 |
| simple_update | 5/5 | 100.0% | 0 |
| time_travel | 5/5 | 100.0% | 0 |
| unanswerable_disputed | 5/5 | 100.0% | 0 |
| unit_format_variants | 5/5 | 100.0% | 0 |
