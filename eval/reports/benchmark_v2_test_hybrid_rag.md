# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| hybrid_rag | benchmark_v2 | test | 8/70 (11.4%) | 0.0% | 8.6% | 26.2% | 0.186 | 0.000 | 0.0% | 10.90 |

## Category Breakdown: hybrid_rag (benchmark_v2/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 2/5 | 40.0% | 2 |
| dependency_constraint | 0/5 | 0.0% | 0 |
| distractors | 2/5 | 40.0% | 1 |
| equal_reliability_dispute | 0/5 | 0.0% | 0 |
| multi_claim | 1/5 | 20.0% | 2 |
| multi_update_chain | 0/5 | 0.0% | 0 |
| near_duplicate_entities | 0/5 | 0.0% | 0 |
| out_of_order | 0/5 | 0.0% | 0 |
| paraphrased_entities | 0/5 | 0.0% | 1 |
| reliability_conflict | 3/5 | 60.0% | 0 |
| simple_update | 0/5 | 0.0% | 0 |
| time_travel | 0/5 | 0.0% | 0 |
| unanswerable_disputed | 0/5 | 0.0% | 0 |
| unit_format_variants | 0/5 | 0.0% | 0 |
