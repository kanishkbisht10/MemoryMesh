# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| memorymesh | benchmark_v2 | test | 64/70 (91.4%) | 90.0% | 1.4% | 86.2% | 0.851 | 0.886 | 95.2% | 234.67 |

## Category Breakdown: memorymesh (benchmark_v2/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 4/5 | 80.0% | 0 |
| dependency_constraint | 5/5 | 100.0% | 0 |
| distractors | 3/5 | 60.0% | 0 |
| equal_reliability_dispute | 5/5 | 100.0% | 0 |
| multi_claim | 4/5 | 80.0% | 1 |
| multi_update_chain | 5/5 | 100.0% | 0 |
| near_duplicate_entities | 5/5 | 100.0% | 0 |
| out_of_order | 4/5 | 80.0% | 0 |
| paraphrased_entities | 5/5 | 100.0% | 0 |
| reliability_conflict | 5/5 | 100.0% | 0 |
| simple_update | 5/5 | 100.0% | 0 |
| time_travel | 5/5 | 100.0% | 0 |
| unanswerable_disputed | 4/5 | 80.0% | 0 |
| unit_format_variants | 5/5 | 100.0% | 0 |
