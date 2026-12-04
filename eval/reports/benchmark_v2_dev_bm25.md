# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bm25 | benchmark_v2 | dev | 25/70 (35.7%) | 0.0% | 32.9% | 78.5% | 0.558 | 0.000 | 0.0% | 0.69 |

## Category Breakdown: bm25 (benchmark_v2/dev)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 2/5 | 40.0% | 3 |
| dependency_constraint | 2/5 | 40.0% | 1 |
| distractors | 3/5 | 60.0% | 2 |
| equal_reliability_dispute | 0/5 | 0.0% | 0 |
| multi_claim | 2/5 | 40.0% | 3 |
| multi_update_chain | 0/5 | 0.0% | 4 |
| near_duplicate_entities | 3/5 | 60.0% | 2 |
| out_of_order | 1/5 | 20.0% | 1 |
| paraphrased_entities | 2/5 | 40.0% | 2 |
| reliability_conflict | 4/5 | 80.0% | 0 |
| simple_update | 1/5 | 20.0% | 2 |
| time_travel | 2/5 | 40.0% | 3 |
| unanswerable_disputed | 0/5 | 0.0% | 0 |
| unit_format_variants | 3/5 | 60.0% | 0 |
