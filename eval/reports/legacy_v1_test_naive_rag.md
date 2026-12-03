# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| naive_rag | legacy_v1 | test | 17/30 (56.7%) | 0.0% | 26.7% | 82.8% | 0.690 | n/a | n/a | 9.28 |

## Category Breakdown: naive_rag (legacy_v1/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 13/14 | 92.9% | 1 |
| current_state | 2/7 | 28.6% | 3 |
| dependency_flag | 0/1 | 0.0% | 0 |
| dispute | 0/1 | 0.0% | 0 |
| refinement | 0/1 | 0.0% | 0 |
| time_travel | 2/6 | 33.3% | 4 |
