# MemoryMesh v3 — Conflict-Aware, Grounded & Reproducibly Evaluated AI Memory

MemoryMesh is a local-first, zero-paid-API long-term memory system for AI agents and engineering infrastructure. Incoming statements, PRs, Terraform states, and chat updates are normalized, compared against active/historical graph state, routed through **REPLACE**, **MODIFY**, **COEXIST**, **REJECT**, or **DISPUTED**, synthesized with explicit **status + citations + abstention**, and audited against a multi-baseline evaluation harness.

---

## v3 Architecture

```mermaid
flowchart TD
    UI["Streamlit UI (app.py — 10 Tabs incl. Ask & Evaluation)"] --> SVC["memorymesh/service.py (MemoryService)"]
    API["FastAPI REST (memorymesh/api.py)"] --> SVC
    MCP["MCP Server (memorymesh/mcp_server.py)"] --> SVC
    CON["Connectors & CLI (memorymesh/connectors/)"] --> SVC

    SVC --> PIPE["Ingest Pipeline (Steps 1-6)<br/>Multi-Claim Extract -> Canonicalize -> Token-Diff Guard -> NLI+Rules -> Policy & Consensus Decide"]
    SVC --> RET["Hybrid Retriever + Cross-Encoder<br/>BM25 + SQLite Embeddings (RRF) -> ms-marco-MiniLM-L-6-v2"]
    SVC --> ANS["Answer Synthesizer (answering.py)<br/>Grounded Citations + Disputed / Unknown Abstention Guard"]
    SVC --> REV["Review Queue + Reliability Learner<br/>Beta(alpha, beta) Guarded Priors + Human Adjudication"]
    SVC --> EXTRA["DiffEngine / ConstraintEngine / Consolidation / GraphGuard"]

    PIPE & RET & ANS & REV & EXTRA --> STORE["MemoryStore (SQLite WAL + RLock, schema v6) + NetworkX MultiDiGraph"]
```

---

## Key Upgrades in MemoryMesh v3

1. **Evaluation Harness & Split Integrity (`eval/harness.py`, `eval/metrics.py`)**
   - Standardized metrics: **QA Accuracy**, **Abstention Accuracy**, **Staleness Error**, **Hit@5**, **MRR**, **Extraction F1**, **Decision Accuracy**, and **Median/p95 Latency**.
   - SHA-256 locked `test` split (`eval/datasets/benchmark_v2/test_manifest.sha256`) enforced by a split guard so tuning only runs on `dev`.
2. **14-Category `benchmark_v2` & Fair Baseline Ladder (`eval/datasets/benchmark_v2/`, `memorymesh/baselines/`)**
   - `168` messages & `140` questions (`70 dev` / `70 test`, 10/category) testing out-of-order arrivals, multi-claim updates, near-duplicate entities, paraphrased subjects, distractor chatter, unit/format equivalence, and unanswerable/disputed queries.
   - Four baselines sharing cached SQLite float32 embeddings: `BM25System`, `NaiveRAGSystem`, `HybridRAGSystem` (RRF), and `StrongRAGSystem` (BM25 + Dense RRF + `ms-marco-MiniLM-L-6-v2` cross-encoder reranker + metadata filters).
3. **Hybrid Retrieval + Token-Diff Entity Guard (`memorymesh/retrieval/`, `memorymesh/normalizer.py`)**
   - Combines BM25 + persisted SQLite embeddings via RRF (`RETRIEVAL_MODE = "hybrid_rerank"`) + cross-encoder reranking.
   - Replaces legacy single-letter suffix checks with `ENTITY_GUARD = "token_diff"` (`ServerEast`/`ServerWest`, `AuthAlpha`/`AuthBeta`, `GatewayPrime`/`GatewaySpare` never falsely merge).
4. **Canonicalization, Multi-Claim Extraction & Per-Attribute Consensus (`memorymesh/canonicalizer.py`, `memorymesh/policies.py`)**
   - Normalizes equivalent values deterministically (`15 minutes == 900 seconds`, SemVer `v3.12 == 3.12`, ISO dates), splits compound updates cleanly, filters noisy distractors, and supports per-attribute cardinality policies (`latest_wins`, `append_history`, `coexist_by_context`) + multi-source reliability consensus.
5. **Grounded Answer Synthesis & Hallucination Guard (`memorymesh/answering.py`)**
   - Emits inline citations and structured uncertainty (`current`, `historical`, `disputed` reporting both sides + `needs_review`, or `unknown` abstention), plus numeric/entity verification (`verify_grounded_output`).
6. **Guarded Bayesian Source Reliability Learning (`memorymesh/reliability.py`)**
   - SQLite schema **v6** (`source_reliability_stats`, `reliability_history`) with `Beta(alpha, beta)` posteriors, cold-start threshold (`min_updates_before_shift`), and per-step delta cap (`max_delta_per_update`), updated by human adjudications and authoritative confirmations (`ENABLE_RELIABILITY_LEARNING`).
7. **Public Benchmark Adapter (`eval/adapters/longmemeval.py`)**
   - Evaluates any local `LongMemEval` JSON dataset natively through the MemoryMesh harness, verified offline on a seeded 16-instance subset from `xiaowu0162/longmemeval-cleaned`.

---

## Verified Benchmark Results

### 1. Frozen `legacy_v1` Regression Gate (30 Questions, 47 Messages)
| System | QA Correct | QA Accuracy |
|---|---:|---:|
| **MemoryMesh v3** | **30 / 30** | **100.0%** |
| Naive Append-Only RAG | 17 / 30 | 56.7% |

### 2. Locked `benchmark_v2/test` Split (70 Questions, 14 Categories — Run Once, Zero Tuning on Test)
| System | QA Correct | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **MemoryMesh v3** | **64/70 (91.4%)** | **90.0%** | **1.4%** | **86.2%** | **0.851** | **0.886** | **95.2%** | 234.67 |
| Strong RAG (`BM25+Dense+Rerank+Filter`) | 14/70 (20.0%) | 0.0% | 1.4% | 27.7% | 0.246 | n/a | n/a | 138.12 |
| Naive RAG (Dense) | 12/70 (17.1%) | 0.0% | 5.7% | 27.7% | 0.222 | n/a | n/a | 10.63 |
| Hybrid RAG (`BM25+Dense RRF`) | 8/70 (11.4%) | 0.0% | 8.6% | 26.2% | 0.186 | n/a | n/a | 10.90 |
| BM25 Only | 8/70 (11.4%) | 0.0% | 10.0% | 26.2% | 0.186 | n/a | n/a | 0.16 |

*(Before v3 upgrades, the v2 engine scored `19/70 (27.1%)` with `0.242` Extraction F1, `67.9%` Decision Accuracy, and `18.6%` Staleness Error on `benchmark_v2/dev`.)*

### 3. Single-Flag Ablation Summary (`benchmark_v2/dev`, Full v3 = `63/70` / `90.0%`)
| Ablation Variant | QA Correct | Delta vs Full | Key Effect |
|---|---:|---:|---|
| Full v3 (default flags) | 63/70 (90.0%) | +0.0% | Abstention `80.0%`, MRR `0.850`, Extraction F1 `0.886` |
| `- Reranker` (`retrieval_mode="hybrid"`) | 62/70 (88.6%) | -1.4% | Abstention drops to `70.0%`, latency speeds up `239ms -> 19ms` |
| `BM25 Only` | 59/70 (84.3%) | -5.7% | Semantic paraphrases & MRR degrade |
| `Legacy Suffix Entity Guard` | 60/70 (85.7%) | -4.3% | Qualified entities (`ServerEast`/`ServerWest`) falsely collide |
| `No Value Canonicalizer` | 60/70 (85.7%) | -4.3% | Unit/version variants (`15 minutes` vs `900s`) miss matches (`Decision Acc 91.7%`) |
| `No Multi-Claim Splitting` | 59/70 (84.3%) | -5.7% | Compound sentences drop Extraction F1 `0.886 -> 0.819` |
| `No Answer Synthesis` | 61/70 (87.1%) | -2.9% | Abstention drops `80.0% -> 60.0%`, Staleness doubles (`1.4% -> 2.9%`) |
| `Reliability Learning On` (cold-start guarded) | 63/70 (90.0%) | +0.0% | Preserves zero-regression priors until >= 3 adjudications |

### 4. Public Subset: LongMemEval (`seed=42`, 16 Instances, Offline Mode)
| System | QA Correct | Abstention Rate | Median (ms) |
|---|---:|---:|---:|
| **Strong RAG** | **5/16 (31.2%)** | 0.0% | 271.32 |
| Naive RAG | 3/16 (18.8%) | 0.0% | 248.48 |
| MemoryMesh (offline rules only) | 0/16 (0.0%) | **93.8%** | 0.08 |

**Honest Limitation & Domain Boundary:** LongMemEval consists of open-domain conversational user-assistant chats (`"I've been living in Harajuku..."`) rather than structured engineering/system claims. Running MemoryMesh completely *offline* (without live Gemini/Groq/Ollama extraction) causes the deterministic rule extractor to reject unparseable dialogue and abstain cleanly (`93.8%` `unknown`) rather than hallucinate corrupted triples, whereas Strong RAG scores `31.2%` over raw chat turns. Pair MemoryMesh with a live/cached LLM extractor when targeting unstructured conversational corpora.

---

## Quickstart Commands

```powershell
# 1. Verify full test suite (v1 + v2 + v3 Phases 0-8)
.\.venv\Scripts\python.exe -m pytest -v

# 2. Validate benchmark integrity & SHA-256 test manifest
.\.venv\Scripts\python.exe -m scripts.validate_benchmark

# 3. Run dev evaluation or ablations (NEVER tunes on locked test)
.\.venv\Scripts\python.exe -m scripts.run_eval --dataset benchmark_v2 --split dev --system memorymesh,strong_rag,naive_rag
.\.venv\Scripts\python.exe -m scripts.run_ablations

# 4. Run LongMemEval public subset offline check
.\.venv\Scripts\python.exe -m scripts.run_public_eval

# 5. Rebuild precomputed demo database & launch Streamlit (10 tabs incl. Ask & Evaluation)
.\.venv\Scripts\python.exe -m scripts.build_demo
.\.venv\Scripts\streamlit.exe run app.py

# 6. Run local FastAPI server or MCP server
.\.venv\Scripts\python.exe -m memorymesh.api
.\.venv\Scripts\python.exe -m memorymesh.mcp_server
```

See [DEMO_SCRIPT.md](DEMO_SCRIPT.md) for a 3-minute live walkthrough and [CHANGELOG.md](CHANGELOG.md) for all schema migrations (`v1`–`v6`).
