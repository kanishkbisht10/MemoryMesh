# From Append-Only RAG to Verified, Conflict-Aware AI Memory: Inside MemoryMesh v3.1

Most "long-term memory" implementations for AI agents follow the same recipe: embed every message, insert it into a vector store, and retrieve top-$k$ chunks by cosine similarity. That breaks as soon as two facts disagree—when a server upgrades from Python 3.11 to 3.12, when `prod` and `staging` legitimately differ, or when a Slack rumor contradicts an architecture doc.

**MemoryMesh** began as a 5-day solo build to solve that with zero paid APIs (**30/30** vs. **17/30** for Naive RAG). **MemoryMesh v2** turned that core engine into a thread-safe, multi-interface platform (SQLite WAL, FastAPI, MCP server, Terraform/GitHub/Jira/Slack connectors, cross-entity constraints, and human review queues). **MemoryMesh v3** introduced a multi-category evaluation harness, hybrid+rerank retrieval, canonicalization, grounded answer synthesis, and guarded reliability learning.

In **MemoryMesh v3.1**, I put those v3 results under a microscope—and found a hidden evaluator bug suppressing the baselines, rebuilt a **400-question world-split benchmark (`benchmark_v3`)** with **95% Wilson confidence intervals**, added a fair timestamp-aware **StrongRAGReader** baseline, and wired a free rate-limited **Gemini → Groq router** alongside offline deterministic execution.

---

## Step 1: Stress-Testing v2 Until It Broke (`benchmark_v2`)

Our original 30-question scenario (`legacy_v1`) was too clean. So I built an automated evaluation harness (`eval/harness.py`, `eval/metrics.py`) and a 14-category benchmark (`benchmark_v2`, 140 questions across `dev` and SHA-256 locked `test`). Running the untouched v2 engine on `benchmark_v2/dev` plunged accuracy from `100.0%` to **19/70 (27.1%)** (`0.242` Extraction F1, `67.9%` Decision Accuracy, `18.6%` Staleness Error).

---

## Step 2: What v3.1 Caught That v3 Missed (Scientific Honesty First)

When v3 first posted `91.4%` vs `20.0%` for `StrongRAG`, something smelled wrong: how could `BM25 + Dense + Cross-Encoder` score only `27.7% Hit@5`?

Writing `scripts/audit_dev_failures.py` uncovered a bug in `eval/metrics.py`:
- Our boundary regex `(?![a-z0-9.])` rejected trailing sentence periods (`"PostgreSQL 16."`, `"5671."`) on raw unformatted RAG chunks!
- Fixing it to `(?![a-z0-9]|\.\d)` immediately raised `StrongRAG` on `benchmark_v2/dev` from `20.0%` to its honest **`47/70 (67.1%)`** (`Hit@5 90.8%`).

To eliminate every remaining benchmark weakness in **v3.1**, I applied five discipline upgrades:
1. **Fair Reader Baseline (`StrongRAGReader`)**: Built `memorymesh/baselines/strong_rag_reader.py` so top-5 `StrongRAG` chunks pass through a timestamp-, reliability-, and dispute-aware reader (`strong_rag_reader`), not bare chunk concatenation.
2. **400-Question `benchmark_v3` Split Strictly by World (`scripts/generate_benchmark_v3.py`)**:
   - **`dev` (200 questions, 714 messages across 4 isolated worlds)** including a **520-message enterprise `stress_scale` world**.
   - **Locked `test` (200 unseen questions, 592 messages across 5 fresh worlds)** including an independent **520-message `stress_scale` world**, SHA-256 protected (`eval/datasets/benchmark_v3/test_manifest.sha256`), zero overlapping entities or duplicate question templates, evaluated **strictly once** with **95% Wilson CIs**.
3. **Free Multi-Provider Gemini → Groq Router (`memorymesh/llm_router.py`)**: Implemented `.env` auto-loading, sliding-window `RPM/RPD` limiters, exponential backoff across `gemini-2.5-flash` -> `gemini-2.5-flash-lite` -> Groq `llama-3.3-70b-versatile` -> `llama-3.1-8b-instant`, batched claim extraction, content-hash resumable caching, JSON repair retries, cross-provider judging, and guarded borderline entity adjudication—all tested cleanly while keeping **100% offline deterministic execution** when API keys are unset.
4. **Dev-Only Accuracy & Scale Fixes (`extractor.py`, `retriever.py`, `answering.py`)**: Verb-before-attribute phrasing (`updated metrics port to 9200`), `"for legacy tests"` context stripping, SQL DB shorthand rules, region context mapping (`us-east`/`eu-west`), an **entity-indexed retrieval safety net** for graphs with `> 40` valid facts, ownership/stem matching, and stricter `unknown` abstention.

---

## Core Architecture (v3 + v3.1)

1. **Hybrid Retrieval + Cross-Encoder + Entity Safety Net**: Persistent SQLite float32 embeddings (`schema v5`) fused with BM25 via RRF (`RETRIEVAL_MODE = "hybrid_rerank"`), reranked by `cross-encoder/ms-marco-MiniLM-L-6-v2`, plus an entity-indexed candidate safety net at scale.
2. **Token-Diff Entity Guard (`ENTITY_GUARD = "token_diff"`)**: Prevents qualifier pairs like `ServerEast` / `ServerWest` or `AuthAlpha` / `AuthBeta` from merging while canonicalizing surface formatting variants.
3. **Canonicalization, Multi-Claim Splitting & Consensus (`canonicalizer.py`, `policies.py`)**: Normalizes durations (`15 minutes == 900s`), storage sizes, SemVer, and ISO dates; splits compound updates; enforces `latest_wins` / `append_history` / `coexist_by_context`.
4. **Grounded Answer Synthesis & Hallucination Guard (`answering.py`)**: Outputs `current`, `historical`, `disputed`, or `unknown` answers with inline provenance citations and entity/number grounding checks (`verify_grounded_output`).
5. **Guarded Bayesian Reliability Learning (`reliability.py`, schema v6)**: `Beta(alpha, beta)` posteriors updated via human Review Queue adjudications—honestly documented as a `+0.0%` delta on single-pass static benchmarks and designed for interactive multi-session deployments.

---

## Verified Benchmark Results (v3.1 Final — Offline Deterministic Mode)

### 1. Frozen `legacy_v1` Regression Gate (30 Questions)
- **MemoryMesh v3.1**: **30 / 30 (100.0%)**
- **Naive Append-Only RAG**: **17 / 30 (56.7%)**

### 2. Locked `benchmark_v3/test` Split (200 Unseen Questions, 5 Fresh Worlds, 15 Categories — Run Once)

| System | QA Correct (95% CI) | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **MemoryMesh v3.1** | **188/200 (94.0%) [89.8–96.5%]** | **97.7%** | **2.5%** | 87.1% | **0.856** | **0.993** | **99.3%** | 464.87 |
| **Strong RAG Reader** | 123/200 (61.5%) [54.6–68.0%] | 9.1% | 4.0% | 85.3% | 0.743 | — | — | 129.79 |
| **Strong RAG** | 106/200 (53.0%) [46.1–59.8%] | 0.0% | 9.5% | 85.3% | 0.743 | — | — | 132.06 |
| **Naive RAG** | 101/200 (50.5%) [43.6–57.4%] | 0.0% | 19.0% | **90.2%** | 0.747 | — | — | 15.40 |
| **Hybrid RAG** | 82/200 (41.0%) [34.4–47.9%] | 0.0% | 23.0% | 87.1% | 0.671 | — | — | 15.28 |
| **BM25 Only** | 75/200 (37.5%) [31.1–44.4%] | 0.0% | 22.0% | 84.0% | 0.619 | — | — | 0.18 |

- **At 520-message enterprise scale (`t5_stress_500`)**: MemoryMesh scored **39/40 (97.5%)**, vs. **18/40 (45.0%)** for Strong RAG Reader and **15/40 (37.5%)** for raw Strong RAG.
- **Dev vs. Test Generalization**: `benchmark_v3/dev` scored **195/200 (97.5%) [94.3–98.9%]** vs. locked `test` **188/200 (94.0%) [89.8–96.5%]**—a clean 3.5-point gap with zero test-set overfitting.

### 3. Single-Flag Ablations (`benchmark_v3/dev`, Full v3.1 = `195/200` / `97.5%`)
- Removing **Answer Synthesis**: **-9.0%** (`177/200`, Abstention drops **100.0% -> 51.7%**, Staleness **0.0% -> 1.5%**)
- Switching to **BM25 Only**: **-8.5%** (`178/200`, Hit@5 **81.4%**, MRR **0.780**)
- Removing **Multi-Claim Splitting**: **-6.0%** (`183/200`, Extraction F1 **0.951**, Decision Acc **98.2%**)
- Reverting to **Legacy Suffix Entity Guard**: **-5.0%** (`185/200`, Staleness **0.5%**)
- Disabling **Value Canonicalizer**: **-5.0%** (`185/200`, Decision Acc **98.9%**)
- Disabling **Cross-Encoder Reranker**: **-0.5%** (`194/200`), latency drops **432.23 ms -> 16.32 ms**
- Enabling **Reliability Learning**: **+0.0%** (`195/200`) on static single-pass runs

### 4. Public LongMemEval Subset (`seed=42`, 50 Instances, Offline Mode)
- **Strong RAG Reader**: **16/50 (32.0%)** (0.0% abstention)
- **Strong RAG**: **16/50 (32.0%)** (0.0% abstention)
- **Naive RAG**: **9/50 (18.0%)** (0.0% abstention)
- **MemoryMesh (offline deterministic rules)**: **0/50 (0.0%)**, **92.0% clean abstention**

Open-domain user dialogue requires live/cached LLM extraction (`FreeLLMRouter` in `.env`); offline engineering regexes reject dialogue rather than storing noisy triples.

---

## Try MemoryMesh v3.1 Locally

```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m scripts.validate_benchmark --dataset all
.\.venv\Scripts\python.exe -m scripts.build_demo
.\.venv\Scripts\streamlit.exe run app.py
```

Open **💬 Ask** to inspect grounded citations and abstentions, or **📈 Evaluation** to explore the 200-question `benchmark_v3` locked test charts, 95% CIs, ablations, and LongMemEval comparison.
