# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy (95% CI) | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| memorymesh | benchmark_v3 | dev | 195/200 (97.5%) [94.3–98.9%] | 100.0% | 0.0% | 90.2% | 0.886 | 0.975 | 100.0% | 294.97 |
| strong_rag_reader | benchmark_v3 | dev | 136/200 (68.0%) [61.3–74.1%] | 6.9% | 2.0% | 87.4% | 0.763 | 0.000 | 0.0% | 155.75 |
| strong_rag | benchmark_v3 | dev | 124/200 (62.0%) [55.1–68.4%] | 0.0% | 9.0% | 87.4% | 0.763 | 0.000 | 0.0% | 162.28 |
| naive_rag | benchmark_v3 | dev | 84/200 (42.0%) [35.4–48.9%] | 0.0% | 33.0% | 89.6% | 0.647 | 0.000 | 0.0% | 11.25 |
| bm25 | benchmark_v3 | dev | 77/200 (38.5%) [32.0–45.4%] | 0.0% | 29.0% | 79.2% | 0.581 | 0.000 | 0.0% | 0.21 |

## Category Breakdown: memorymesh (benchmark_v3/dev)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 13/13 | 100.0% | 0 |
| dependency_constraint | 13/13 | 100.0% | 0 |
| distractors | 12/12 | 100.0% | 0 |
| equal_reliability_dispute | 11/11 | 100.0% | 0 |
| multi_claim | 14/14 | 100.0% | 0 |
| multi_update_chain | 11/11 | 100.0% | 0 |
| near_duplicate_entities | 13/13 | 100.0% | 0 |
| out_of_order | 9/11 | 81.8% | 0 |
| paraphrased_entities | 11/12 | 91.7% | 0 |
| reliability_conflict | 12/12 | 100.0% | 0 |
| simple_update | 11/12 | 91.7% | 0 |
| stress_scale | 24/25 | 96.0% | 0 |
| time_travel | 14/14 | 100.0% | 0 |
| unanswerable_disputed | 14/14 | 100.0% | 0 |
| unit_format_variants | 13/13 | 100.0% | 0 |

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

## Category Breakdown: bm25 (benchmark_v3/dev)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 6/13 | 46.2% | 7 |
| dependency_constraint | 6/13 | 46.2% | 2 |
| distractors | 6/12 | 50.0% | 5 |
| equal_reliability_dispute | 0/11 | 0.0% | 0 |
| multi_claim | 5/14 | 35.7% | 7 |
| multi_update_chain | 0/11 | 0.0% | 8 |
| near_duplicate_entities | 9/13 | 69.2% | 4 |
| out_of_order | 3/11 | 27.3% | 2 |
| paraphrased_entities | 4/12 | 33.3% | 4 |
| reliability_conflict | 9/12 | 75.0% | 1 |
| simple_update | 2/12 | 16.7% | 6 |
| stress_scale | 14/25 | 56.0% | 5 |
| time_travel | 6/14 | 42.9% | 7 |
| unanswerable_disputed | 0/14 | 0.0% | 0 |
| unit_format_variants | 7/13 | 53.8% | 0 |
