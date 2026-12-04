# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| naive_rag | benchmark_v2 | dev | 29/70 (41.4%) | 0.0% | 34.3% | 90.8% | 0.641 | 0.000 | 0.0% | 30.84 |

## Category Breakdown: naive_rag (benchmark_v2/dev)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 5/5 | 100.0% | 0 |
| dependency_constraint | 1/5 | 20.0% | 3 |
| distractors | 3/5 | 60.0% | 0 |
| equal_reliability_dispute | 0/5 | 0.0% | 0 |
| multi_claim | 4/5 | 80.0% | 1 |
| multi_update_chain | 1/5 | 20.0% | 3 |
| near_duplicate_entities | 4/5 | 80.0% | 1 |
| out_of_order | 1/5 | 20.0% | 4 |
| paraphrased_entities | 3/5 | 60.0% | 2 |
| reliability_conflict | 2/5 | 40.0% | 2 |
| simple_update | 2/5 | 40.0% | 3 |
| time_travel | 1/5 | 20.0% | 4 |
| unanswerable_disputed | 0/5 | 0.0% | 0 |
| unit_format_variants | 2/5 | 40.0% | 1 |
