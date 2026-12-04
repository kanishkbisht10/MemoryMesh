# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy (95% CI) | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| naive_rag | benchmark_v3 | test | 101/200 (50.5%) [43.6–57.4%] | 0.0% | 19.0% | 90.2% | 0.747 | 0.000 | 0.0% | 15.40 |

## Category Breakdown: naive_rag (benchmark_v3/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 11/15 | 73.3% | 2 |
| dependency_constraint | 2/5 | 40.0% | 2 |
| distractors | 6/7 | 85.7% | 1 |
| equal_reliability_dispute | 0/4 | 0.0% | 0 |
| multi_claim | 8/9 | 88.9% | 1 |
| multi_update_chain | 2/3 | 66.7% | 1 |
| near_duplicate_entities | 8/12 | 66.7% | 4 |
| out_of_order | 1/3 | 33.3% | 1 |
| paraphrased_entities | 9/21 | 42.9% | 9 |
| reliability_conflict | 4/9 | 44.4% | 2 |
| simple_update | 9/14 | 64.3% | 5 |
| stress_scale | 25/40 | 62.5% | 4 |
| time_travel | 14/22 | 63.6% | 6 |
| unanswerable_disputed | 0/29 | 0.0% | 0 |
| unit_format_variants | 2/7 | 28.6% | 0 |
