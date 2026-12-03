# From Append-Only RAG to Verified, Conflict-Aware AI Memory: Inside MemoryMesh v3

Most "long-term memory" implementations for AI agents follow the same recipe: embed every message, insert it into a vector store, and retrieve top-$k$ chunks by cosine similarity. That breaks as soon as two facts disagree—when a server upgrades from Python 3.11 to 3.12, when `prod` and `staging` legitimately differ, or when a Slack rumor contradicts an architecture doc.

**MemoryMesh** began as a 5-day solo build to solve that with zero paid APIs. **MemoryMesh v2** turned that core engine into a thread-safe, multi-interface platform (SQLite WAL, FastAPI, MCP server, Terraform/GitHub/Jira/Slack connectors, cross-entity constraints, and human review queues), scoring **30/30 (100.0%)** on our 30-question conflict benchmark (vs. **17/30 / 56.7%** for Naive RAG).

In **MemoryMesh v3**, I set out to answer a tougher credibility question: *where does v2 actually fail under adversarial, realistic data—and can we measure every single architectural fix honestly with locked test splits and ablations?*

---

## Step 1: Stress-Testing v2 Until It Broke (`benchmark_v2`)

Our original 30-question scenario (`legacy_v1`) was too clean. So before upgrading any model or rule, I built an automated evaluation harness (`eval/harness.py`, `eval/metrics.py`) and a **14-category benchmark (`benchmark_v2`)** containing **168 messages** and **140 questions** split cleanly into:
- **`dev` (70 questions, 5 per category)**: used for engineering diagnostics and ablations.
- **Locked `test` (70 questions, 5 per category)**: protected by a SHA-256 manifest (`test_manifest.sha256`) and split guard so it was evaluated **strictly once** after all flags and code were finalized.

Running the untouched v2 engine on `benchmark_v2/dev` exposed immediate cracks—its accuracy plunged from `100.0%` to **19/70 (27.1%)**, with **0.242 Extraction F1**, **67.9% Decision Accuracy**, and an **18.6% Staleness Error** caused by:
- Near-duplicate entities (`ServerEast` vs `ServerWest`, `AuthAlpha` vs `AuthBeta`) tripping simple single-letter suffix guards.
- Compound sentences, distractor chatter, and paraphrased attributes going unparsed.
- Duration/version format variants (`15 minutes` vs `900 seconds`, `v3.12` vs `3.12`) failing exact equality checks.
- Missing explicit abstention on out-of-scope or unanswerable queries.

---

## What Changed in MemoryMesh v3 (Phases 0–8)

### 1. Fair Baseline Ladder & Persistent SQLite Embeddings (Phases 0–2)
Instead of comparing only against naive cosine RAG, MemoryMesh v3 evaluates against four baselines sharing persisted float32 embeddings in SQLite (`schema v5` `embeddings_cache`):
- **`BM25System`**: lexical ranking via `rank_bm25`.
- **`NaiveRAGSystem`**: dense `all-MiniLM-L6-v2` append-only chunks.
- **`HybridRAGSystem`**: BM25 + dense fused via Reciprocal Rank Fusion (`RRF`).
- **`StrongRAGSystem`**: BM25 + dense RRF + **`cross-encoder/ms-marco-MiniLM-L-6-v2`** reranker + explicit metadata filtering (`context`, `as_of`).

### 2. Hybrid Retrieval + Token-Diff Entity Guard (Phase 3)
- **`HybridRetrieverCore` & `CrossEncoderReranker` (`memorymesh/retrieval/`)**: Fuses BM25 + persistent dense SQLite vectors via RRF and reranks top candidates (`RETRIEVAL_MODE = "hybrid_rerank"`), verified up to **5,000 nodes** within sub-second p95 latency.
- **`ENTITY_GUARD = "token_diff"` (`memorymesh/normalizer.py`)**: Compares differing alphanumeric qualifier tokens (`east` vs `west`, `alpha` vs `beta`, `prime` vs `spare`, trailing digits) rather than just 1-character suffixes, while still merging surface punctuation/filler variants (`"Auth-Alpha service"` -> `AuthAlpha`).

### 3. Canonicalization, Multi-Claim Splitting & Consensus Policies (Phase 4)
- **`canonicalizer.py`**: Deterministic normalization for durations (`15 minutes == 900s`), storage sizes, SemVer (`Python v3.12 == 3.12`), and ISO dates.
- **`extractor.py` & `policies.py`**: Multi-claim sentence splitting, explicit distractor rejection logging (`REJECT` with `[]` claims), per-attribute cardinality policies (`latest_wins`, `append_history`, `coexist_by_context`), and reliability-weighted multi-source consensus in `DecisionEngine`.
- Together on `dev`, **Extraction F1 jumped from `0.242 -> 0.886`** and **Decision Accuracy from `67.9% -> 95.2%`**.

### 4. Grounded Answer Synthesis & Hallucination Guard (Phase 5)
- **`AnswerSynthesizer` (`memorymesh/answering.py`) + UI 💬 Ask tab**: Produces structured answers with inline citations, explicit `status` (`current`, `historical`, `disputed`, or `unknown` abstention), `needs_review` badges, and `verify_grounded_output` which rejects any rendered numbers or entities not grounded in retrieved memory nodes.
- Added an optional cached LLM judge fallback (`eval/metrics.py`) while keeping deterministic keyword/status grading primary.

### 5. Guarded Bayesian Source Reliability Learning (Phase 6)
- **Schema v6 (`source_reliability_stats`, `reliability_history`) + `SourceReliabilityLearner` (`memorymesh/reliability.py`)**: Maintains `Beta(alpha, beta)` posteriors per source, updated by human Review Queue adjudications and authoritative corroborations. Protected by a cold-start threshold (`min_updates_before_shift = 3`) and per-step delta cap (`max_delta_per_update = 0.08`) so small episodes cannot swing priors wildly.

### 6. Honest Public Benchmark Testing (`LongMemEval`, Phase 7)
- Built `eval/adapters/longmemeval.py` and sampled **16 real instances** (`seed=42`, 8 `knowledge-update` + 8 `temporal-reasoning`) from `xiaowu0162/longmemeval-cleaned/longmemeval_oracle.json`—evaluated completely **offline** (no live LLM calls):
  - **Strong RAG**: **5/16 (31.2%)**
  - **Naive RAG**: **3/16 (18.8%)**
  - **MemoryMesh (offline deterministic extractor)**: **0/16 (0.0%)**, **93.8% abstention rate**
- **Why include this result?** Because transparency builds credibility: open-domain user chats (`"I've been living in Harajuku..."`) fall outside deterministic infrastructure regex rules. Rather than hallucinate corrupt graph triples, MemoryMesh cleanly abstains (`unknown`) until paired with a live/cached LLM extractor.

---

## Verified Benchmark Results (v3 Final)

### Frozen `legacy_v1` Regression Gate (30 Questions)
- **MemoryMesh v3**: **30 / 30 (100.0%)**
- **Naive Append-Only RAG**: **17 / 30 (56.7%)**

### Locked `benchmark_v2/test` Split (70 Questions, 14 Categories — Run Once)

| System | QA Correct | Abstention | Staleness Error | Hit@5 | MRR | Extraction F1 | Decision Acc | Median Latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **MemoryMesh v3** | **64/70 (91.4%)** | **90.0%** | **1.4%** | **86.2%** | **0.851** | **0.886** | **95.2%** | 234.67 ms |
| **Strong RAG** (`BM25+Dense+Rerank+Filter`) | 14/70 (20.0%) | 0.0% | 1.4% | 27.7% | 0.246 | — | — | 138.12 ms |
| **Naive RAG** (Dense) | 12/70 (17.1%) | 0.0% | 5.7% | 27.7% | 0.222 | — | — | 10.63 ms |
| **Hybrid RAG** (`BM25+Dense RRF`) | 8/70 (11.4%) | 0.0% | 8.6% | 26.2% | 0.186 | — | — | 10.90 ms |
| **BM25 Only** | 8/70 (11.4%) | 0.0% | 10.0% | 26.2% | 0.186 | — | — | 0.16 ms |

### Ablation Findings (`benchmark_v2/dev`, Full v3 = `63/70` / `90.0%`)
Toggling each v3 flag individually proved where accuracy comes from:
- Removing **Multi-Claim Splitting**: **-5.7%** (`59/70`, Extraction F1 `0.819`)
- Switching to **BM25 Only**: **-5.7%** (`59/70`)
- Reverting to **Legacy Suffix Entity Guard**: **-4.3%** (`60/70`)
- Disabling **Value Canonicalizer**: **-4.3%** (`60/70`, Decision Acc `91.7%`)
- Disabling **Answer Synthesis**: **-2.9%** (`61/70`), Abstention drops **80.0% -> 60.0%**, Staleness doubles (**1.4% -> 2.9%**)
- Disabling **Cross-Encoder Reranker**: **-1.4%** (`62/70`), Abstention **70.0%**, while median latency speeds up from `239.69 ms -> 19.15 ms`

---

## Real Engineering Bugs Caught Along the Way

1. **Shared Extraction Cache Mutation**: Earlier harness runs wrote directly to `data/extraction_cache.json`, leaking eval state back into the demo store until `MemoryMeshSystem` copied caches into an isolated `TemporaryDirectory` per run.
2. **Stuck Active Disputes on Authoritative Corroboration**: When an `official_docs` update agreed with one side of an active dispute, `DecisionEngine` originally kept the sibling node `disputed` instead of marking the corroborated winner `current` and closing all sibling disputed nodes as `historical`. Fixing that unlocked clean dispute settlement without breaking earlier `dispute` tests.
3. **Evaluator Substring Trap & Cold-Start Overfitting**: Boundary-aware token matching fixed false keyword failures (`"500 req/s"` matching inside `"2500 req/s"`), and gating reliability learning behind `min_updates_before_shift` prevented small benchmarks from skewing priors prematurely.

---

## Try MemoryMesh v3 Locally

```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m scripts.validate_benchmark
.\.venv\Scripts\python.exe -m scripts.build_demo
.\.venv\Scripts\streamlit.exe run app.py
```

Open the new **💬 Ask** tab to test grounded answers with citations and abstentions, or **📈 Evaluation** to explore the locked test charts and ablation tables interactively.
