# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| strong_rag | benchmark_v2 | dev | 47/70 (67.1%) | 0.0% | 8.6% | 90.8% | 0.799 | 0.000 | 0.0% | 385.88 |

## Category Breakdown: strong_rag (benchmark_v2/dev)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 4/5 | 80.0% | 1 |
| dependency_constraint | 3/5 | 60.0% | 0 |
| distractors | 4/5 | 80.0% | 0 |
| equal_reliability_dispute | 0/5 | 0.0% | 0 |
| multi_claim | 5/5 | 100.0% | 0 |
| multi_update_chain | 5/5 | 100.0% | 0 |
| near_duplicate_entities | 4/5 | 80.0% | 1 |
| out_of_order | 1/5 | 20.0% | 2 |
| paraphrased_entities | 4/5 | 80.0% | 1 |
| reliability_conflict | 3/5 | 60.0% | 1 |
| simple_update | 5/5 | 100.0% | 0 |
| time_travel | 5/5 | 100.0% | 0 |
| unanswerable_disputed | 0/5 | 0.0% | 0 |
| unit_format_variants | 4/5 | 80.0% | 0 |
