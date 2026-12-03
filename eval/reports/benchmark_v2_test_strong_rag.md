# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| strong_rag | benchmark_v2 | test | 14/70 (20.0%) | 0.0% | 1.4% | 27.7% | 0.246 | 0.000 | 0.0% | 138.12 |

## Category Breakdown: strong_rag (benchmark_v2/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 3/5 | 60.0% | 1 |
| dependency_constraint | 0/5 | 0.0% | 0 |
| distractors | 2/5 | 40.0% | 0 |
| equal_reliability_dispute | 0/5 | 0.0% | 0 |
| multi_claim | 4/5 | 80.0% | 0 |
| multi_update_chain | 0/5 | 0.0% | 0 |
| near_duplicate_entities | 1/5 | 20.0% | 0 |
| out_of_order | 0/5 | 0.0% | 0 |
| paraphrased_entities | 2/5 | 40.0% | 0 |
| reliability_conflict | 2/5 | 40.0% | 0 |
| simple_update | 0/5 | 0.0% | 0 |
| time_travel | 0/5 | 0.0% | 0 |
| unanswerable_disputed | 0/5 | 0.0% | 0 |
| unit_format_variants | 0/5 | 0.0% | 0 |
