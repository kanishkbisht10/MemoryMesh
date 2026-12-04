# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| hybrid_rag | benchmark_v2 | dev | 26/70 (37.1%) | 0.0% | 34.3% | 84.6% | 0.579 | 0.000 | 0.0% | 33.96 |

## Category Breakdown: hybrid_rag (benchmark_v2/dev)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 2/5 | 40.0% | 3 |
| dependency_constraint | 2/5 | 40.0% | 2 |
| distractors | 3/5 | 60.0% | 1 |
| equal_reliability_dispute | 0/5 | 0.0% | 0 |
| multi_claim | 2/5 | 40.0% | 3 |
| multi_update_chain | 0/5 | 0.0% | 4 |
| near_duplicate_entities | 3/5 | 60.0% | 2 |
| out_of_order | 1/5 | 20.0% | 2 |
| paraphrased_entities | 2/5 | 40.0% | 2 |
| reliability_conflict | 4/5 | 80.0% | 0 |
| simple_update | 1/5 | 20.0% | 2 |
| time_travel | 3/5 | 60.0% | 2 |
| unanswerable_disputed | 0/5 | 0.0% | 0 |
| unit_format_variants | 3/5 | 60.0% | 1 |
