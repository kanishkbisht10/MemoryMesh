# MemoryMesh v3.1 — Conflict-Aware, Grounded & Reproducibly Evaluated AI Memory

MemoryMesh is a local-first, zero-paid-API long-term memory system for AI agents and engineering infrastructure. Incoming statements, PRs, Terraform states, and chat updates are normalized, compared against active/historical graph state, routed through **REPLACE**, **MODIFY**, **COEXIST**, **REJECT**, or **DISPUTED**, synthesized with explicit **status + citations + abstention**, and audited against a multi-baseline evaluation harness.

---

## v3.1 Architecture

```mermaid
flowchart TD
    UI["Streamlit UI (app.py — 10 Tabs incl. Ask & Evaluation)"] --> SVC["memorymesh/service.py (MemoryService)"]
    API["FastAPI REST (memorymesh/api.py)"] --> SVC
    MCP["MCP Server (memorymesh/mcp_server.py)"] --> SVC
    CON["Connectors & CLI (memorymesh/connectors/)"] --> SVC

    SVC --> PIPE["Ingest Pipeline (Steps 1-6)<br/>Multi-Claim + Optional FreeLLMRouter -> Canonicalize -> Token-Diff Guard -> NLI+Rules -> Policy & Consensus"]
    SVC --> RET["Hybrid Retriever + Cross-Encoder<br/>BM25 + SQLite Embeddings (RRF) + Entity Safety Net -> ms-marco-MiniLM-L-6-v2"]
    SVC --> ANS["Answer Synthesizer (answering.py)<br/>Grounded Citations + Disputed / Unknown Abstention Guard"]
    SVC --> REV["Review Queue + Reliability Learner<br/>Beta(alpha, beta) Guarded Priors + Human Adjudication"]
    SVC --> EXTRA["DiffEngine / ConstraintEngine / Consolidation / GraphGuard"]

    PIPE & RET & ANS & REV & EXTRA --> STORE["MemoryStore (SQLite WAL + RLock, schema v6) + NetworkX MultiDiGraph"]
```

---

## Key Upgrades in MemoryMesh v3.1

1. **Evaluator Audit & 95% Confidence Intervals (`eval/metrics.py`, `eval/harness.py`, `scripts/audit_dev_failures.py`)**
   - Diagnosed and fixed a trailing sentence-period regex bug in `contains_term` (`(?![a-z0-9]|\.\d)` instead of `(?![a-z0-9.])`) that had falsely rejected valid raw chunks like `"PostgreSQL 16."` on RAG baselines—moving `strong_rag` on `benchmark_v2/dev` from an artificially low `20.0%` to its true **`67.1%`** (`Hit@5 90.8%`).
   - Added **95% Wilson score confidence intervals (`qa_ci_95`)** across all evaluation reports and multi-world grouping (`world_id`).
2. **Expanded 400-Question `benchmark_v3` Split Strictly by World (`eval/datasets/benchmark_v3/`)**
   - `1,306` messages & `400` questions (`200 dev` across 4 worlds / `200 test` across 5 unseen worlds, `15` categories including **`stress_scale` with 520-message enterprise worlds**).
   - Zero shared entities and zero overlapping question templates between `dev` and SHA-256 locked `test` (`eval/datasets/benchmark_v3/test_manifest.sha256`).
3. **Fair Reader Baseline (`memorymesh/baselines/strong_rag_reader.py`)**
   - `StrongRAGReaderSystem`: `StrongRAG` + timestamp/reliability/conflict-aware answer synthesis over top-5 chunks (`strong_rag_reader`), creating an apples-to-apples RAG + reader comparison instead of comparing graph answers only against raw chunk concatenation.
4. **Free Multi-Provider Gemini → Groq Router & Resumable Cache (`memorymesh/llm_router.py`)**
   - Implements `FreeLLMRouter` with local `.env` loading, per-provider sliding-window `RPM/RPD` rate limiters, exponential backoff failover across Gemini free-tier models (`gemini-2.5-flash` -> `gemini-2.5-flash-lite`) and Groq (`llama-3.3-70b-versatile` -> `llama-3.1-8b-instant`), batched claim extraction, content-hash resumable JSON caching, JSON repair retries, cross-provider LLM judging, and borderline entity-merge adjudication (`BORDERLINE_ENTITY_LOW..HIGH`, protected by `ENTITY_GUARD = "token_diff"`).
   - *Offline Guarantee:* If `GEMINI_API_KEY` / `GROQ_API_KEY` are not set in `.env`, all pipelines run cleanly offline using deterministic rules without failing.
5. **Dev-Driven Accuracy & Scale Levers (`extractor.py`, `retriever.py`, `answering.py`)**
   - Verb-before-attribute phrasing, `"for legacy/integration tests"` context stripping, SQL DB shorthand rules, region context mapping (`us-east`/`eu-west`), entity-indexed retrieval safety net for large (`>40`-node) graphs, ownership/stem relevance matching, and stricter `unknown` abstention guards (`ABSTENTION_MIN_CONFIDENCE`).

---

## Verified Benchmark Results (v3.1 — Offline Deterministic Mode)

### 1. Frozen `legacy_v1` Regression Gate (30 Questions, 47 Messages)
| System | QA Correct | QA Accuracy |
|---|---:|---:|
| **MemoryMesh v3.1** | **30 / 30** | **100.0%** |
| Naive Append-Only RAG | 17 / 30 | 56.7% |

### 2. Locked `benchmark_v3/test` Split (200 Unseen Questions, 5 Fresh Worlds, 15 Categories — Run Once, Zero Tuning on Test)
| System | QA Correct (95% CI) | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **MemoryMesh v3.1** | **188/200 (94.0%) [89.8–96.5%]** | **97.7%** | **2.5%** | 87.1% | **0.856** | **0.993** | **99.3%** | 464.87 |
| Strong RAG Reader (`BM25+Dense+Rerank+Filter+Reader`) | 123/200 (61.5%) [54.6–68.0%] | 9.1% | 4.0% | 85.3% | 0.743 | — | — | 129.79 |
| Strong RAG (`BM25+Dense+Rerank+Filter`) | 106/200 (53.0%) [46.1–59.8%] | 0.0% | 9.5% | 85.3% | 0.743 | — | — | 132.06 |
| Naive RAG (Dense) | 101/200 (50.5%) [43.6–57.4%] | 0.0% | 19.0% | **90.2%** | 0.747 | — | — | 15.40 |
| Hybrid RAG (`BM25+Dense RRF`) | 82/200 (41.0%) [34.4–47.9%] | 0.0% | 23.0% | 87.1% | 0.671 | — | — | 15.28 |
| BM25 Only | 75/200 (37.5%) [31.1–44.4%] | 0.0% | 22.0% | 84.0% | 0.619 | — | — | 0.18 |

- On the **520-message enterprise `stress_scale` world (`t5_stress_500`)**: MemoryMesh scored **39/40 (97.5%)**, vs. **18/40 (45.0%)** for Strong RAG Reader, **15/40 (37.5%)** for Strong RAG, and **25/40 (62.5%)** for Naive RAG.
- On `benchmark_v3/dev` (200 questions): MemoryMesh scored **195/200 (97.5%) [94.3–98.9%]** (with `100.0%` Abstention Accuracy and `0.0%` Staleness Error), vs. **136/200 (68.0%)** for Strong RAG Reader and **124/200 (62.0%)** for Strong RAG.

### 3. Single-Flag Ablation Summary (`benchmark_v3/dev`, Full v3.1 = `195/200` / `97.5%`)
| Ablation Variant | QA Correct | Delta vs Full | Key Effect |
|---|---:|---:|---|
| Full v3.1 (default flags) | 195/200 (97.5%) | +0.0% | Abstention `100.0%`, Staleness `0.0%`, MRR `0.886`, Extraction F1 `0.975` |
| `- Answer Synthesis` | 177/200 (88.5%) | -9.0% | Abstention drops `100.0% -> 51.7%`, Staleness rises to `1.5%` |
| `BM25 Only` | 178/200 (89.0%) | -8.5% | Semantic paraphrases drop (`Hit@5 81.4%`, `MRR 0.780`) |
| `- Multi-Claim Splitting` | 183/200 (91.5%) | -6.0% | Compound updates drop (`Extraction F1 0.975 -> 0.951`, `Hit@5 83.1%`) |
| `Legacy Suffix Entity Guard` | 185/200 (92.5%) | -5.0% | Near-duplicate entities (`ServerEast`/`ServerWest`) collide |
| `- Value Canonicalizer` | 185/200 (92.5%) | -5.0% | Unit/SemVer normalization misses (`Decision Acc 98.9%`) |
| `- Cross-Encoder Reranker` | 194/200 (97.0%) | -0.5% | Median latency drops `432.23 ms -> 16.32 ms` |
| `Reliability Learning On` | 195/200 (97.5%) | +0.0% | `+0.0%` on static single-pass benchmarks; useful across multi-session adjudications |

### 4. Public Subset: LongMemEval (`seed=42`, 50 Instances, Offline Mode)
| System | QA Correct | Abstention Rate | Median (ms) |
|---|---:|---:|---:|
| **Strong RAG Reader** | **16/50 (32.0%)** | 0.0% | 717.03 |
| **Strong RAG** | **16/50 (32.0%)** | 0.0% | 380.50 |
| Naive RAG | 9/50 (18.0%) | 0.0% | 308.73 |
| MemoryMesh (offline rules only) | 0/50 (0.0%) | **92.0%** | 0.11 |

**Honest Domain & Offline Scope:** Open-domain conversational user chats (`"I've been living in Harajuku..."`) fall outside MemoryMesh's offline engineering regex rules. Without live API keys in `.env`, MemoryMesh cleanly abstains (`92.0%` `unknown`) instead of storing garbage triples. The `FreeLLMRouter` architecture is implemented and unit-tested (`tests/test_v3_1.py`); drop `GEMINI_API_KEY` and/or `GROQ_API_KEY` into `.env` to run live/cached LLM extraction on conversational corpora.

---

## Quickstart Commands

```powershell
# Install project dependencies in the virtual environment before first use
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 1. Verify full test suite (v1 + v2 + v3 + v3.1)
.\.venv\Scripts\python.exe -m pytest -v

# 2. Validate v2 & v3 benchmarks and SHA-256 test manifests
.\.venv\Scripts\python.exe -m scripts.validate_benchmark --dataset all

# 3. Run dev evaluation or ablations on benchmark_v3 (NEVER tunes on locked test)
.\.venv\Scripts\python.exe -m scripts.run_eval --dataset benchmark_v3 --split dev --system memorymesh,strong_rag_reader,strong_rag,naive_rag,bm25
.\.venv\Scripts\python.exe -m scripts.run_ablations --dataset benchmark_v3

# 4. Run LongMemEval public subset check (50 instances)
.\.venv\Scripts\python.exe -m scripts.run_public_eval --limit 50

# 5. Rebuild precomputed demo database & launch Streamlit (10 tabs incl. Ask & Evaluation)
.\.venv\Scripts\python.exe -m scripts.build_demo
.\.venv\Scripts\python.exe -m streamlit run app.py

# 6. Run local FastAPI server or MCP server
.\.venv\Scripts\python.exe -m memorymesh.api
.\.venv\Scripts\python.exe -m memorymesh.mcp_server

# 7. Build & launch the React web UI (served cleanly at http://127.0.0.1:8000/)
npm --prefix frontend install
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m memorymesh.api
```

*(Optional Live LLM Extraction: create `.env` with `GEMINI_API_KEY=...` and/or `GROQ_API_KEY=...` to populate the cached Gemini->Groq router.)*

See [DEMO_SCRIPT.md](DEMO_SCRIPT.md) for a 3-minute live walkthrough and [CHANGELOG.md](CHANGELOG.md) for all schema migrations (`v1`–`v6`).
