# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| memorymesh | benchmark_v2 | test | 64/70 (91.4%) | 90.0% | 1.4% | 86.2% | 0.851 | 0.886 | 95.2% | 234.67 |
| strong_rag | benchmark_v2 | test | 14/70 (20.0%) | 0.0% | 1.4% | 27.7% | 0.246 | 0.000 | 0.0% | 138.12 |
| hybrid_rag | benchmark_v2 | test | 8/70 (11.4%) | 0.0% | 8.6% | 26.2% | 0.186 | 0.000 | 0.0% | 10.90 |
| naive_rag | benchmark_v2 | test | 12/70 (17.1%) | 0.0% | 5.7% | 27.7% | 0.222 | 0.000 | 0.0% | 10.63 |
| bm25 | benchmark_v2 | test | 8/70 (11.4%) | 0.0% | 10.0% | 26.2% | 0.186 | 0.000 | 0.0% | 0.16 |

## Category Breakdown: memorymesh (benchmark_v2/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 4/5 | 80.0% | 0 |
| dependency_constraint | 5/5 | 100.0% | 0 |
| distractors | 3/5 | 60.0% | 0 |
| equal_reliability_dispute | 5/5 | 100.0% | 0 |
| multi_claim | 4/5 | 80.0% | 1 |
| multi_update_chain | 5/5 | 100.0% | 0 |
| near_duplicate_entities | 5/5 | 100.0% | 0 |
| out_of_order | 4/5 | 80.0% | 0 |
| paraphrased_entities | 5/5 | 100.0% | 0 |
| reliability_conflict | 5/5 | 100.0% | 0 |
| simple_update | 5/5 | 100.0% | 0 |
| time_travel | 5/5 | 100.0% | 0 |
| unanswerable_disputed | 4/5 | 80.0% | 0 |
| unit_format_variants | 5/5 | 100.0% | 0 |

## Category Breakdown: strong_rag (benchmark_v2/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 3/5 | 60.0% | 1 |
| dependency_constraint | 0/5 | 0.0% | 0 |
| distractors | 2/5 | 40.0% | 0 |
| equal_reliability_dispute | 0/5 | 0.0% | 0 |
| multi_claim | 4/5 | 80.0% | 0 |
| multi_update_chain | 0/5 | 0.0% | 0 |
| near_duplicate_entities | 1/5 | 20.0% | 0 |
| out_of_order | 0/5 | 0.0% | 0 |
| paraphrased_entities | 2/5 | 40.0% | 0 |
| reliability_conflict | 2/5 | 40.0% | 0 |
| simple_update | 0/5 | 0.0% | 0 |
| time_travel | 0/5 | 0.0% | 0 |
| unanswerable_disputed | 0/5 | 0.0% | 0 |
| unit_format_variants | 0/5 | 0.0% | 0 |

## Category Breakdown: hybrid_rag (benchmark_v2/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 2/5 | 40.0% | 2 |
| dependency_constraint | 0/5 | 0.0% | 0 |
| distractors | 2/5 | 40.0% | 1 |
| equal_reliability_dispute | 0/5 | 0.0% | 0 |
| multi_claim | 1/5 | 20.0% | 2 |
| multi_update_chain | 0/5 | 0.0% | 0 |
| near_duplicate_entities | 0/5 | 0.0% | 0 |
| out_of_order | 0/5 | 0.0% | 0 |
| paraphrased_entities | 0/5 | 0.0% | 1 |
| reliability_conflict | 3/5 | 60.0% | 0 |
| simple_update | 0/5 | 0.0% | 0 |
| time_travel | 0/5 | 0.0% | 0 |
| unanswerable_disputed | 0/5 | 0.0% | 0 |
| unit_format_variants | 0/5 | 0.0% | 0 |

## Category Breakdown: naive_rag (benchmark_v2/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 4/5 | 80.0% | 0 |
| dependency_constraint | 0/5 | 0.0% | 0 |
| distractors | 2/5 | 40.0% | 0 |
| equal_reliability_dispute | 0/5 | 0.0% | 0 |
| multi_claim | 2/5 | 40.0% | 1 |
| multi_update_chain | 0/5 | 0.0% | 0 |
| near_duplicate_entities | 0/5 | 0.0% | 0 |
| out_of_order | 0/5 | 0.0% | 0 |
| paraphrased_entities | 2/5 | 40.0% | 2 |
| reliability_conflict | 1/5 | 20.0% | 1 |
| simple_update | 0/5 | 0.0% | 0 |
| time_travel | 0/5 | 0.0% | 0 |
| unanswerable_disputed | 0/5 | 0.0% | 0 |
| unit_format_variants | 1/5 | 20.0% | 0 |

## Category Breakdown: bm25 (benchmark_v2/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 2/5 | 40.0% | 2 |
| dependency_constraint | 0/5 | 0.0% | 0 |
| distractors | 2/5 | 40.0% | 2 |
| equal_reliability_dispute | 0/5 | 0.0% | 0 |
| multi_claim | 1/5 | 20.0% | 2 |
| multi_update_chain | 0/5 | 0.0% | 0 |
| near_duplicate_entities | 0/5 | 0.0% | 0 |
| out_of_order | 0/5 | 0.0% | 0 |
| paraphrased_entities | 0/5 | 0.0% | 1 |
| reliability_conflict | 3/5 | 60.0% | 0 |
| simple_update | 0/5 | 0.0% | 0 |
| time_travel | 0/5 | 0.0% | 0 |
| unanswerable_disputed | 0/5 | 0.0% | 0 |
| unit_format_variants | 0/5 | 0.0% | 0 |
