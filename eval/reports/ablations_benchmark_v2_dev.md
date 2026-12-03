# MemoryMesh v3 Ablation Study (`benchmark_v2/dev`)

| Variant | QA Correct | QA Acc | Delta vs Full | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Full v3 (all flags default) | 63/70 | 90.0% | +0.0% | 80.0% | 1.4% | 86.2% | 0.850 | 0.886 | 95.2% | 239.69 |
| No Cross-Encoder Reranker (hybrid) | 62/70 | 88.6% | -1.4% | 70.0% | 1.4% | 86.2% | 0.833 | 0.886 | 95.2% | 19.15 |
| Vector Only (no BM25 / no reranker) | 63/70 | 90.0% | +0.0% | 80.0% | 1.4% | 86.2% | 0.854 | 0.886 | 95.2% | 13.16 |
| BM25 Only | 59/70 | 84.3% | -5.7% | 80.0% | 1.4% | 86.2% | 0.835 | 0.886 | 95.2% | 4.33 |
| Legacy Suffix Entity Guard | 60/70 | 85.7% | -4.3% | 80.0% | 1.4% | 86.2% | 0.827 | 0.886 | 94.0% | 431.72 |
| No Value Canonicalizer | 60/70 | 85.7% | -4.3% | 80.0% | 1.4% | 83.1% | 0.813 | 0.886 | 91.7% | 241.25 |
| No Per-Attribute Policies | 63/70 | 90.0% | +0.0% | 80.0% | 1.4% | 86.2% | 0.850 | 0.886 | 95.2% | 495.61 |
| No Multi-Source Consensus | 63/70 | 90.0% | +0.0% | 80.0% | 1.4% | 86.2% | 0.850 | 0.886 | 95.2% | 627.06 |
| No Multi-Claim Splitting | 59/70 | 84.3% | -5.7% | 80.0% | 0.0% | 80.0% | 0.788 | 0.819 | 90.5% | 656.97 |
| No Answer Synthesis | 61/70 | 87.1% | -2.9% | 60.0% | 2.9% | 86.2% | 0.850 | 0.886 | 95.2% | 350.01 |
| With Reliability Learning On (cold-start guarded) | 63/70 | 90.0% | +0.0% | 80.0% | 1.4% | 86.2% | 0.850 | 0.886 | 95.2% | 590.91 |
