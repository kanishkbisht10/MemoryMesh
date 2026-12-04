# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy (95% CI) | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| naive_rag | benchmark_v3 | dev | 84/200 (42.0%) [35.4–48.9%] | 0.0% | 33.0% | 89.6% | 0.647 | 0.000 | 0.0% | 11.25 |

## Category Breakdown: naive_rag (benchmark_v3/dev)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 12/13 | 92.3% | 1 |
| dependency_constraint | 3/13 | 23.1% | 7 |
| distractors | 6/12 | 50.0% | 1 |
| equal_reliability_dispute | 0/11 | 0.0% | 0 |
| multi_claim | 9/14 | 64.3% | 4 |
| multi_update_chain | 1/11 | 9.1% | 8 |
| near_duplicate_entities | 11/13 | 84.6% | 2 |
| out_of_order | 3/11 | 27.3% | 8 |
| paraphrased_entities | 7/12 | 58.3% | 5 |
| reliability_conflict | 5/12 | 41.7% | 5 |
| simple_update | 4/12 | 33.3% | 8 |
| stress_scale | 14/25 | 56.0% | 5 |
| time_travel | 4/14 | 28.6% | 10 |
| unanswerable_disputed | 0/14 | 0.0% | 0 |
| unit_format_variants | 5/13 | 38.5% | 2 |
