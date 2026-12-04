# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy (95% CI) | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| strong_rag_reader | benchmark_v3 | test | 123/200 (61.5%) [54.6–68.0%] | 9.1% | 4.0% | 85.3% | 0.743 | 0.000 | 0.0% | 129.79 |

## Category Breakdown: strong_rag_reader (benchmark_v3/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 14/15 | 93.3% | 0 |
| dependency_constraint | 4/5 | 80.0% | 0 |
| distractors | 6/7 | 85.7% | 1 |
| equal_reliability_dispute | 0/4 | 0.0% | 0 |
| multi_claim | 9/9 | 100.0% | 0 |
| multi_update_chain | 3/3 | 100.0% | 0 |
| near_duplicate_entities | 12/12 | 100.0% | 0 |
| out_of_order | 2/3 | 66.7% | 0 |
| paraphrased_entities | 14/21 | 66.7% | 3 |
| reliability_conflict | 6/9 | 66.7% | 0 |
| simple_update | 12/14 | 85.7% | 2 |
| stress_scale | 18/40 | 45.0% | 2 |
| time_travel | 19/22 | 86.4% | 0 |
| unanswerable_disputed | 4/29 | 13.8% | 0 |
| unit_format_variants | 0/7 | 0.0% | 0 |
