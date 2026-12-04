# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy (95% CI) | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| strong_rag | benchmark_v3 | test | 106/200 (53.0%) [46.1–59.8%] | 0.0% | 9.5% | 85.3% | 0.743 | 0.000 | 0.0% | 132.06 |

## Category Breakdown: strong_rag (benchmark_v3/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 9/15 | 60.0% | 5 |
| dependency_constraint | 4/5 | 80.0% | 0 |
| distractors | 5/7 | 71.4% | 2 |
| equal_reliability_dispute | 0/4 | 0.0% | 0 |
| multi_claim | 9/9 | 100.0% | 0 |
| multi_update_chain | 3/3 | 100.0% | 0 |
| near_duplicate_entities | 9/12 | 75.0% | 3 |
| out_of_order | 2/3 | 66.7% | 0 |
| paraphrased_entities | 14/21 | 66.7% | 3 |
| reliability_conflict | 5/9 | 55.6% | 1 |
| simple_update | 12/14 | 85.7% | 2 |
| stress_scale | 15/40 | 37.5% | 3 |
| time_travel | 19/22 | 86.4% | 0 |
| unanswerable_disputed | 0/29 | 0.0% | 0 |
| unit_format_variants | 0/7 | 0.0% | 0 |
