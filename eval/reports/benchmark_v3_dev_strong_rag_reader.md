# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy (95% CI) | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| strong_rag_reader | benchmark_v3 | dev | 136/200 (68.0%) [61.3–74.1%] | 6.9% | 2.0% | 87.4% | 0.763 | 0.000 | 0.0% | 155.75 |

## Category Breakdown: strong_rag_reader (benchmark_v3/dev)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 13/13 | 100.0% | 0 |
| dependency_constraint | 8/13 | 61.5% | 0 |
| distractors | 9/12 | 75.0% | 0 |
| equal_reliability_dispute | 0/11 | 0.0% | 0 |
| multi_claim | 14/14 | 100.0% | 0 |
| multi_update_chain | 11/11 | 100.0% | 0 |
| near_duplicate_entities | 12/13 | 92.3% | 0 |
| out_of_order | 3/11 | 27.3% | 0 |
| paraphrased_entities | 10/12 | 83.3% | 2 |
| reliability_conflict | 9/12 | 75.0% | 0 |
| simple_update | 11/12 | 91.7% | 0 |
| stress_scale | 14/25 | 56.0% | 1 |
| time_travel | 13/14 | 92.9% | 1 |
| unanswerable_disputed | 2/14 | 14.3% | 0 |
| unit_format_variants | 7/13 | 53.8% | 0 |
