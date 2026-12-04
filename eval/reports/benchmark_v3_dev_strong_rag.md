# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy (95% CI) | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| strong_rag | benchmark_v3 | dev | 124/200 (62.0%) [55.1–68.4%] | 0.0% | 9.0% | 87.4% | 0.763 | 0.000 | 0.0% | 162.28 |

## Category Breakdown: strong_rag (benchmark_v3/dev)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 10/13 | 76.9% | 3 |
| dependency_constraint | 8/13 | 61.5% | 0 |
| distractors | 9/12 | 75.0% | 0 |
| equal_reliability_dispute | 0/11 | 0.0% | 0 |
| multi_claim | 14/14 | 100.0% | 0 |
| multi_update_chain | 11/11 | 100.0% | 0 |
| near_duplicate_entities | 10/13 | 76.9% | 2 |
| out_of_order | 3/11 | 27.3% | 4 |
| paraphrased_entities | 10/12 | 83.3% | 2 |
| reliability_conflict | 7/12 | 58.3% | 2 |
| simple_update | 11/12 | 91.7% | 0 |
| stress_scale | 11/25 | 44.0% | 4 |
| time_travel | 13/14 | 92.9% | 1 |
| unanswerable_disputed | 0/14 | 0.0% | 0 |
| unit_format_variants | 7/13 | 53.8% | 0 |
