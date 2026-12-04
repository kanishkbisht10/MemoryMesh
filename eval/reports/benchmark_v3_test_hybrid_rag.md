# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy (95% CI) | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| hybrid_rag | benchmark_v3 | test | 82/200 (41.0%) [34.4–47.9%] | 0.0% | 23.0% | 87.1% | 0.671 | 0.000 | 0.0% | 15.28 |

## Category Breakdown: hybrid_rag (benchmark_v3/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 5/15 | 33.3% | 7 |
| dependency_constraint | 3/5 | 60.0% | 1 |
| distractors | 5/7 | 71.4% | 2 |
| equal_reliability_dispute | 0/4 | 0.0% | 0 |
| multi_claim | 5/9 | 55.6% | 1 |
| multi_update_chain | 0/3 | 0.0% | 2 |
| near_duplicate_entities | 7/12 | 58.3% | 5 |
| out_of_order | 2/3 | 66.7% | 0 |
| paraphrased_entities | 9/21 | 42.9% | 8 |
| reliability_conflict | 3/9 | 33.3% | 3 |
| simple_update | 5/14 | 35.7% | 7 |
| stress_scale | 20/40 | 50.0% | 6 |
| time_travel | 15/22 | 68.2% | 4 |
| unanswerable_disputed | 0/29 | 0.0% | 0 |
| unit_format_variants | 3/7 | 42.9% | 0 |
