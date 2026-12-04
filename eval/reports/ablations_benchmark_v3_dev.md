# MemoryMesh v3.1 Ablation Study (`benchmark_v3/dev`)

| Variant | QA Correct | QA Acc | Delta vs Full | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Full v3 (all flags default) | 195/200 | 97.5% | +0.0% | 100.0% | 0.0% | 90.2% | 0.886 | 0.975 | 100.0% | 432.23 |
| No Cross-Encoder Reranker (hybrid) | 194/200 | 97.0% | -0.5% | 100.0% | 0.0% | 89.6% | 0.871 | 0.975 | 100.0% | 16.32 |
| Vector Only (no BM25 / no reranker) | 195/200 | 97.5% | +0.0% | 100.0% | 0.0% | 90.2% | 0.893 | 0.975 | 100.0% | 14.19 |
| BM25 Only | 178/200 | 89.0% | -8.5% | 100.0% | 0.0% | 81.4% | 0.780 | 0.975 | 100.0% | 4.47 |
| Legacy Suffix Entity Guard | 185/200 | 92.5% | -5.0% | 100.0% | 0.5% | 90.2% | 0.872 | 0.975 | 99.6% | 550.04 |
| No Value Canonicalizer | 185/200 | 92.5% | -5.0% | 100.0% | 0.0% | 85.8% | 0.837 | 0.975 | 98.9% | 336.06 |
| No Per-Attribute Policies | 195/200 | 97.5% | +0.0% | 100.0% | 0.0% | 90.2% | 0.886 | 0.975 | 100.0% | 349.50 |
| No Multi-Source Consensus | 195/200 | 97.5% | +0.0% | 100.0% | 0.0% | 90.2% | 0.886 | 0.975 | 100.0% | 362.41 |
| No Multi-Claim Splitting | 183/200 | 91.5% | -6.0% | 100.0% | 0.0% | 83.1% | 0.815 | 0.951 | 98.2% | 373.59 |
| No Answer Synthesis | 177/200 | 88.5% | -9.0% | 51.7% | 1.5% | 90.2% | 0.886 | 0.975 | 100.0% | 210.84 |
| With Reliability Learning On (cold-start guarded) | 195/200 | 97.5% | +0.0% | 100.0% | 0.0% | 90.2% | 0.886 | 0.975 | 100.0% | 353.99 |
