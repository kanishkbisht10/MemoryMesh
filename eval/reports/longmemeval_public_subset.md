# LongMemEval Public Subset Evaluation (Phase 7)

Seeded stratified sample (`seed=42`, `50` instances across `knowledge-update` & `temporal-reasoning`) from `xiaowu0162/longmemeval-cleaned/longmemeval_oracle.json`.
Note: Evaluated offline without live LLM extraction — conversational user turns expose the exact domain boundary between MemoryMesh's offline technical extractor (which abstains cleanly rather than guessing) and full-text RAG. Provide `GEMINI_API_KEY` / `GROQ_API_KEY` in `.env` and run with live router caching to evaluate conversational LLM extraction.

| System | Correct / Total | QA Accuracy | Abstention Rate | Median Latency (ms) |
|---|---:|---:|---:|---:|
| memorymesh | 0/50 | 0.0% | 92.0% | 0.11 |
| strong_rag_reader | 16/50 | 32.0% | 0.0% | 717.03 |
| strong_rag | 16/50 | 32.0% | 0.0% | 380.50 |
| naive_rag | 9/50 | 18.0% | 0.0% | 308.73 |
