# MemoryMesh v3 Evaluation Report

| System | Dataset | Split | QA Accuracy (95% CI) | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| memorymesh | benchmark_v3 | test | 188/200 (94.0%) [89.8–96.5%] | 97.7% | 2.5% | 87.1% | 0.856 | 0.993 | 99.3% | 464.87 |
| strong_rag_reader | benchmark_v3 | test | 123/200 (61.5%) [54.6–68.0%] | 9.1% | 4.0% | 85.3% | 0.743 | 0.000 | 0.0% | 129.79 |
| strong_rag | benchmark_v3 | test | 106/200 (53.0%) [46.1–59.8%] | 0.0% | 9.5% | 85.3% | 0.743 | 0.000 | 0.0% | 132.06 |
| hybrid_rag | benchmark_v3 | test | 82/200 (41.0%) [34.4–47.9%] | 0.0% | 23.0% | 87.1% | 0.671 | 0.000 | 0.0% | 15.28 |
| naive_rag | benchmark_v3 | test | 101/200 (50.5%) [43.6–57.4%] | 0.0% | 19.0% | 90.2% | 0.747 | 0.000 | 0.0% | 15.40 |
| bm25 | benchmark_v3 | test | 75/200 (37.5%) [31.1–44.4%] | 0.0% | 22.0% | 84.0% | 0.619 | 0.000 | 0.0% | 0.18 |

## Category Breakdown: memorymesh (benchmark_v3/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 15/15 | 100.0% | 0 |
| dependency_constraint | 5/5 | 100.0% | 0 |
| distractors | 6/7 | 85.7% | 1 |
| equal_reliability_dispute | 4/4 | 100.0% | 0 |
| multi_claim | 9/9 | 100.0% | 0 |
| multi_update_chain | 1/3 | 33.3% | 1 |
| near_duplicate_entities | 12/12 | 100.0% | 0 |
| out_of_order | 3/3 | 100.0% | 0 |
| paraphrased_entities | 18/21 | 85.7% | 1 |
| reliability_conflict | 8/9 | 88.9% | 0 |
| simple_update | 12/14 | 85.7% | 1 |
| stress_scale | 39/40 | 97.5% | 0 |
| time_travel | 20/22 | 90.9% | 1 |
| unanswerable_disputed | 29/29 | 100.0% | 0 |
| unit_format_variants | 7/7 | 100.0% | 0 |

## Category Breakdown: strong_rag_reader (benchmark_v3/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 14/15 | 93.3% | 0 |
| dependency_constraint | 4/5 | 80.0% | 0 |
| distractors | 6/7 | 85.7% | 1 |
| equal_reliability_dispute | 0/4 | 0.0% | 0 |
| multi_claim | 9/9 | 100.0% | 0 |
| multi_update_chain | 3/3 | 100.0% | 0 |
| near_duplicate_entities | 12/12 | 100.0% | 0 |
| out_of_order | 2/3 | 66.7% | 0 |
| paraphrased_entities | 14/21 | 66.7% | 3 |
| reliability_conflict | 6/9 | 66.7% | 0 |
| simple_update | 12/14 | 85.7% | 2 |
| stress_scale | 18/40 | 45.0% | 2 |
| time_travel | 19/22 | 86.4% | 0 |
| unanswerable_disputed | 4/29 | 13.8% | 0 |
| unit_format_variants | 0/7 | 0.0% | 0 |

## Category Breakdown: strong_rag (benchmark_v3/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 9/15 | 60.0% | 5 |
| dependency_constraint | 4/5 | 80.0% | 0 |
| distractors | 5/7 | 71.4% | 2 |
| equal_reliability_dispute | 0/4 | 0.0% | 0 |
| multi_claim | 9/9 | 100.0% | 0 |
| multi_update_chain | 3/3 | 100.0% | 0 |
| near_duplicate_entities | 9/12 | 75.0% | 3 |
| out_of_order | 2/3 | 66.7% | 0 |
| paraphrased_entities | 14/21 | 66.7% | 3 |
| reliability_conflict | 5/9 | 55.6% | 1 |
| simple_update | 12/14 | 85.7% | 2 |
| stress_scale | 15/40 | 37.5% | 3 |
| time_travel | 19/22 | 86.4% | 0 |
| unanswerable_disputed | 0/29 | 0.0% | 0 |
| unit_format_variants | 0/7 | 0.0% | 0 |

## Category Breakdown: hybrid_rag (benchmark_v3/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 5/15 | 33.3% | 7 |
| dependency_constraint | 3/5 | 60.0% | 1 |
| distractors | 5/7 | 71.4% | 2 |
| equal_reliability_dispute | 0/4 | 0.0% | 0 |
| multi_claim | 5/9 | 55.6% | 1 |
| multi_update_chain | 0/3 | 0.0% | 2 |
| near_duplicate_entities | 7/12 | 58.3% | 5 |
| out_of_order | 2/3 | 66.7% | 0 |
| paraphrased_entities | 9/21 | 42.9% | 8 |
| reliability_conflict | 3/9 | 33.3% | 3 |
| simple_update | 5/14 | 35.7% | 7 |
| stress_scale | 20/40 | 50.0% | 6 |
| time_travel | 15/22 | 68.2% | 4 |
| unanswerable_disputed | 0/29 | 0.0% | 0 |
| unit_format_variants | 3/7 | 42.9% | 0 |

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

## Category Breakdown: bm25 (benchmark_v3/test)

| Category | Correct / Total | Accuracy | Stale |
|---|---:|---:|---:|
| context_coexist | 4/15 | 26.7% | 7 |
| dependency_constraint | 3/5 | 60.0% | 1 |
| distractors | 4/7 | 57.1% | 3 |
| equal_reliability_dispute | 0/4 | 0.0% | 0 |
| multi_claim | 4/9 | 44.4% | 1 |
| multi_update_chain | 0/3 | 0.0% | 2 |
| near_duplicate_entities | 7/12 | 58.3% | 5 |
| out_of_order | 2/3 | 66.7% | 0 |
| paraphrased_entities | 8/21 | 38.1% | 6 |
| reliability_conflict | 2/9 | 22.2% | 4 |
| simple_update | 5/14 | 35.7% | 6 |
| stress_scale | 19/40 | 47.5% | 6 |
| time_travel | 14/22 | 63.6% | 3 |
| unanswerable_disputed | 0/29 | 0.0% | 0 |
| unit_format_variants | 3/7 | 42.9% | 0 |
