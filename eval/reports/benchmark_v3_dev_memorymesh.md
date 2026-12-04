# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy (95% CI) | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| memorymesh | benchmark_v3 | dev | 195/200 (97.5%) [94.3–98.9%] | 100.0% | 0.0% | 90.2% | 0.886 | 0.975 | 100.0% | 294.97 |

## Category Breakdown: memorymesh (benchmark_v3/dev)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 13/13 | 100.0% | 0 |
| dependency_constraint | 13/13 | 100.0% | 0 |
| distractors | 12/12 | 100.0% | 0 |
| equal_reliability_dispute | 11/11 | 100.0% | 0 |
| multi_claim | 14/14 | 100.0% | 0 |
| multi_update_chain | 11/11 | 100.0% | 0 |
| near_duplicate_entities | 13/13 | 100.0% | 0 |
| out_of_order | 9/11 | 81.8% | 0 |
| paraphrased_entities | 11/12 | 91.7% | 0 |
| reliability_conflict | 12/12 | 100.0% | 0 |
| simple_update | 11/12 | 91.7% | 0 |
| stress_scale | 24/25 | 96.0% | 0 |
| time_travel | 14/14 | 100.0% | 0 |
| unanswerable_disputed | 14/14 | 100.0% | 0 |
| unit_format_variants | 13/13 | 100.0% | 0 |
