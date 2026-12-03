# LongMemEval Public Subset Evaluation (Phase 7)

Seeded stratified sample (`seed=42`, 8 `knowledge-update` + 8 `temporal-reasoning`) from `xiaowu0162/longmemeval-cleaned/longmemeval_oracle.json`.
Note: Evaluated offline without live LLM extraction — conversational user turns expose the exact domain boundary between MemoryMesh's offline technical extractor (which abstains cleanly rather than guessing) and full-text RAG.

| System | Correct / Total | QA Accuracy | Abstention Rate | Median Latency (ms) |
|---|---:|---:|---:|---:|
| memorymesh | 0/16 | 0.0% | 93.8% | 0.08 |
| strong_rag | 5/16 | 31.2% | 0.0% | 271.32 |
| naive_rag | 3/16 | 18.8% | 0.0% | 248.48 |
