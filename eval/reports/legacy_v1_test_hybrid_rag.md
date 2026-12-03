# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| hybrid_rag | legacy_v1 | test | 14/30 (46.7%) | 0.0% | 33.3% | 82.8% | 0.644 | n/a | n/a | 9.32 |

## Category Breakdown: hybrid_rag (legacy_v1/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 9/14 | 64.3% | 4 |
| current_state | 1/7 | 14.3% | 4 |
| dependency_flag | 0/1 | 0.0% | 0 |
| dispute | 0/1 | 0.0% | 0 |
| refinement | 0/1 | 0.0% | 0 |
| time_travel | 4/6 | 66.7% | 2 |
