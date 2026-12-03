# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bm25 | legacy_v1 | test | 12/30 (40.0%) | 0.0% | 26.7% | 82.8% | 0.603 | n/a | n/a | 0.12 |

## Category Breakdown: bm25 (legacy_v1/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 8/14 | 57.1% | 4 |
| current_state | 1/7 | 14.3% | 3 |
| dependency_flag | 0/1 | 0.0% | 0 |
| dispute | 0/1 | 0.0% | 0 |
| refinement | 0/1 | 0.0% | 0 |
| time_travel | 3/6 | 50.0% | 1 |
