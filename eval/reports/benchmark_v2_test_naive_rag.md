# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| naive_rag | benchmark_v2 | test | 12/70 (17.1%) | 0.0% | 5.7% | 27.7% | 0.222 | 0.000 | 0.0% | 10.63 |

## Category Breakdown: naive_rag (benchmark_v2/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 4/5 | 80.0% | 0 |
| dependency_constraint | 0/5 | 0.0% | 0 |
| distractors | 2/5 | 40.0% | 0 |
| equal_reliability_dispute | 0/5 | 0.0% | 0 |
| multi_claim | 2/5 | 40.0% | 1 |
| multi_update_chain | 0/5 | 0.0% | 0 |
| near_duplicate_entities | 0/5 | 0.0% | 0 |
| out_of_order | 0/5 | 0.0% | 0 |
| paraphrased_entities | 2/5 | 40.0% | 2 |
| reliability_conflict | 1/5 | 20.0% | 1 |
| simple_update | 0/5 | 0.0% | 0 |
| time_travel | 0/5 | 0.0% | 0 |
| unanswerable_disputed | 0/5 | 0.0% | 0 |
| unit_format_variants | 1/5 | 20.0% | 0 |
