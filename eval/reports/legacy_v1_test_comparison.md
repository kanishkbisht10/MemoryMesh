# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| naive_rag | legacy_v1 | test | 17/30 (56.7%) | 0.0% | 26.7% | 82.8% | 0.690 | n/a | n/a | 9.28 |
| bm25 | legacy_v1 | test | 12/30 (40.0%) | 0.0% | 26.7% | 82.8% | 0.603 | n/a | n/a | 0.12 |
| hybrid_rag | legacy_v1 | test | 14/30 (46.7%) | 0.0% | 33.3% | 82.8% | 0.644 | n/a | n/a | 9.32 |
| strong_rag | legacy_v1 | test | 18/30 (60.0%) | 0.0% | 6.7% | 82.8% | 0.713 | n/a | n/a | 146.00 |
| memorymesh | legacy_v1 | test | 30/30 (100.0%) | 100.0% | 0.0% | 96.5% | 0.966 | n/a | n/a | 11.12 |

## Category Breakdown: naive_rag (legacy_v1/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 13/14 | 92.9% | 1 |
| current_state | 2/7 | 28.6% | 3 |
| dependency_flag | 0/1 | 0.0% | 0 |
| dispute | 0/1 | 0.0% | 0 |
| refinement | 0/1 | 0.0% | 0 |
| time_travel | 2/6 | 33.3% | 4 |

## Category Breakdown: bm25 (legacy_v1/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 8/14 | 57.1% | 4 |
| current_state | 1/7 | 14.3% | 3 |
| dependency_flag | 0/1 | 0.0% | 0 |
| dispute | 0/1 | 0.0% | 0 |
| refinement | 0/1 | 0.0% | 0 |
| time_travel | 3/6 | 50.0% | 1 |

## Category Breakdown: hybrid_rag (legacy_v1/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 9/14 | 64.3% | 4 |
| current_state | 1/7 | 14.3% | 4 |
| dependency_flag | 0/1 | 0.0% | 0 |
| dispute | 0/1 | 0.0% | 0 |
| refinement | 0/1 | 0.0% | 0 |
| time_travel | 4/6 | 66.7% | 2 |

## Category Breakdown: strong_rag (legacy_v1/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 8/14 | 57.1% | 2 |
| current_state | 4/7 | 57.1% | 0 |
| dependency_flag | 0/1 | 0.0% | 0 |
| dispute | 0/1 | 0.0% | 0 |
| refinement | 0/1 | 0.0% | 0 |
| time_travel | 6/6 | 100.0% | 0 |

## Category Breakdown: memorymesh (legacy_v1/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 14/14 | 100.0% | 0 |
| current_state | 7/7 | 100.0% | 0 |
| dependency_flag | 1/1 | 100.0% | 0 |
| dispute | 1/1 | 100.0% | 0 |
| refinement | 1/1 | 100.0% | 0 |
| time_travel | 6/6 | 100.0% | 0 |
