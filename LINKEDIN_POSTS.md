# MemoryMesh — LinkedIn Post Scripts (v1 + v2 + v3 + v3.1)

---

## Day 1 & 2: Building the Foundation, Entity Normalization, and Hybrid Relation Detection for MemoryMesh

Most AI memory systems just append embeddings to a vector store and hope retrieval sorts it out. Over Days 1 and 2 of building **MemoryMesh** (a conflict-aware, zero-paid-API long-term AI memory system), I built the core foundation so memories can actually be structured, normalized, and compared before anything gets stored.

**What I built:**
- **Dual Storage & Graph Layer (`memorymesh/schema.py`)**: Modeled every memory node in SQLite with `subject`, `attribute`, `value`, `context`, `valid_from`, `valid_to`, `source_reliability`, `confidence`, `status` (`current`, `historical`, `disputed`, `rejected`), and `depends_on`, synced to a NetworkX `MultiDiGraph` (`supersedes`, `contradicts`, `depends_on` edges).
- **Cached LLM Extraction (`memorymesh/extractor.py`)**: Built a structured JSON claim extractor using Gemini free tier with Groq as backup, strict schema validation, and local caching (`data/extraction_cache.json`) so repeated runs cost zero API calls.
- **Entity & Attribute Normalization (`memorymesh/normalizer.py`)**: Used local `all-MiniLM-L6-v2` embeddings + `rapidfuzz` fuzzy matching + persistent SQLite aliases so variants like `"Server-A"` and `"py_version"` map to canonical keys.
- **Hybrid Relation Classifier (`memorymesh/relations.py`)**: Combined deterministic rules with a local `cross-encoder/nli-deberta-v3-base` model to classify pairs as `same`, `update`, `contradiction`, `refinement`, or `unrelated`.
- **Test Scenario (`data/scenario_messages.json`)**: Authored a DevOps/infrastructure story packed with version upgrades, `prod` vs. `staging` splits, unreliable Slack rumors, team ownership disputes, and downstream dependencies.

**Problems I faced (and how I fixed them):**
1. **Over-aggressive fuzzy matching merged distinct servers**: My test suite caught that `"ServerB"` matched `"ServerA"` at 85.7% `fuzz.ratio`, silently collapsing two separate servers into one! I added a conflicting-identifier suffix guard (`_has_conflicting_identifier`) and tightened thresholds so `"Server-A"` normalizes to `ServerA`, while `ServerA` and `ServerB` stay strictly distinct.
2. **NLI pitfalls on version strings & offline HuggingFace retries**: Pretrained NLI models can stumble on structured version updates (`Python 3.11` vs. `Python 3.12`), and HuggingFace Hub spent ~50 seconds retrying network `HEAD` checks in offline mode. I routed numeric/version changes through deterministic rules while keeping NLI for ambiguous text/refinements, and switched model loaders to try `local_files_only=True` first.
3. **Python environment DLL mismatch**: Sharing a base environment's older `torchvision` alongside an upgraded `torch` caused noisy DLL warnings inside `transformers` imports—a clean reminder to keep ML dependencies strictly isolated.

#BuildInPublic #AIEngineering #RAG #MemorySystems #Python #NLP

---

## Day 3 & 4: Deterministic Conflict Resolution, Time-Travel Retrieval, and Benchmarking MemoryMesh vs. Naive RAG

Append-only vector RAG can tell you *everything* that was ever said—including outdated configs and unverified Slack rumors. On Days 3 and 4 of **MemoryMesh**, I built the decision engine that turns raw claims into a consistent, time-aware knowledge graph and put it head-to-head against a Naive RAG baseline.

**What I built:**
- **Deterministic Rule Engine (`memorymesh/decision_engine.py`)**: Plain-Python rules (zero LLM calls!) that route every incoming claim into one of five outcomes:
  - `REPLACE`: Newer, reliable claim closes the old fact's `valid_to` (marking it `historical`) and adds a `supersedes` edge.
  - `MODIFY`: Corroborates independent sources (boosting confidence) or merges additive details (e.g., `"Python 3.12"` -> `"Python 3.12 on Ubuntu 24.04"`).
  - `COEXIST`: Keeps `prod` and `staging` facts active side by side without false conflicts.
  - `DISPUTED`: Flags peer conflicts with similar reliability and close timestamps, keeping both with lowered confidence and a `contradicts` edge.
  - `REJECT`: Blocks lower-reliability rumors or stale out-of-order claims from polluting memory while recording them in `decision_log`.
- **Confidence Scoring & Dependency Propagation**: Implemented `source_reliability * time_decay + corroboration_boost`, plus graph traversal so when an upstream fact changes (e.g., `PaymentsDB` or `ServerA` runtime), dependent memories are automatically flagged `needs_review=True`.
- **Time-Travel Retriever & Benchmark (`memorymesh/retriever.py`, `memorymesh/baseline.py`, `memorymesh/evaluator.py`)**: Built `as-of` timestamp + context filtering and evaluated MemoryMesh vs. Naive Append-Only RAG (`all-MiniLM-L6-v2`) across **30 test questions**.

**Problems I faced (and how I fixed them):**
1. **Context isolation vs. dispute resolution**: If you don't partition candidate memories by normalized context first, a `staging` config looks like a contradiction to `prod`. And if an `official_doc` arrives later to settle an active dispute, it needs to close *all* disputed nodes in that scope as `historical`. Handling `same_ctx` vs. `other_ctx` explicitly solved both cleanly.
2. **An evaluator bug hiding a 100% score**: On an early benchmark run, Question 23 (`IngressGateway` prod rate limit = `2500 req/s`) failed even though MemoryMesh returned the exact right value! Why? The forbidden keyword `"500 req/s"` matched as a substring inside `"2500 req/s"`. Adding boundary-aware regex matching fixed the evaluator and revealed the true benchmark score:
   - **MemoryMesh: 30/30 (100.0%)**
   - **Naive Append-Only RAG: 17/30 (56.7%)** (failing on time-travel queries, superseded facts, disputes, and dependency flags).

#AIEngineering #RAG #KnowledgeGraph #Evaluation #Python #BuildInPublic

---

## Day 5: Shipping the Interactive MemoryMesh UI, Time-Travel Slider & Zero-API Demo

Building a conflict-aware memory engine is only half the battle—people need to *see* why a fact was replaced, rejected, or flagged for review. On Day 5, I wrapped **MemoryMesh** in an interactive Streamlit dashboard and locked down a fully offline, reproducible demo.

**What I built (`app.py`, `scripts/build_demo.py`, `README.md`):**
- **Interactive Provenance Graph (PyVis)**: Color-coded NetworkX graph (`current`, `historical`, `disputed`, and red borders for `needs_review` dependent facts) with `supersedes`, `contradicts`, and `depends_on` edges.
- **Temporal Validity Timeline (Plotly)**: Horizontal interval chart showing exact `valid_from -> valid_to` lifespans for every fact across `global`, `prod`, and `staging`.
- **"As-Of" Time-Travel Slider**: Scrub to any date on the timeline to inspect what the AI believed *at that exact point in time*, and compare MemoryMesh answers + provenance side-by-side against Naive RAG.
- **Contradiction & Decision Log + Live Ingestion**: Inspect every `REPLACE`, `MODIFY`, `COEXIST`, `DISPUTED`, and `REJECT` explanation, see flagged downstream dependencies, and ingest new statements live.
- **Precomputed Zero-API Demo (`scripts/build_demo.py`)**: All scenario messages, cached extractions, SQLite state, and 30-question benchmark results (`30/30` vs. `17/30`) are precomputed so the app runs reliably without live API keys.

**Problems I faced (and how I fixed them):**
1. **Cold-start latency in UI testing**: Running automated Streamlit `AppTest` verification initially timed out at 30 seconds because PyTorch + `sentence-transformers` initialized synchronously during the first tab render. Caching the pipeline via `@st.cache_resource` and giving the test harness adequate warm-up time got the full UI verified cleanly.
2. **Framework deprecations**: Caught Streamlit 1.65 deprecation warnings on `use_container_width` and `st.components.v1.html` during automated UI checks, and updated `app.py` to use `width="stretch"` and `st.iframe` cleanly.

#MemoryMesh #AIAgents #Streamlit #KnowledgeGraph #Python #BuildInPublic

---

## MemoryMesh v2: Turning a Prototype into a Multi-Interface, Policy-Checked AI Memory Engine

After shipping MemoryMesh v1, I asked a harder question: *what happens when real engineers, automated CI/CD pipelines, and external AI agents all read and write to the same long-term memory simultaneously?*

Over a 7-phase upgrade (**Phases 0–6**), I evolved **MemoryMesh v2** from a standalone Streamlit demo into a thread-safe, policy-checked, multi-interface memory platform—without losing a single point on our 30-question benchmark (**still 30/30 vs. 17/30 for Naive RAG**).

**What's new in MemoryMesh v2:**
1. **Unified Service Layer, WAL Concurrency & Cycle Guard (Phase 0)**: Added `MemoryService` as the single entry point, enabled SQLite `WAL` mode + `RLock` + `PRAGMA user_version` migrations (`v1` -> `v4`), and built `graph_guard.py` so circular `depends_on` links (`A -> B -> C -> A`) are blocked and logged as `CYCLE_REJECTED`.
2. **Human-in-the-Loop Review Queue + Out-of-Order Dependencies (Phase 1)**: Added a **Review Queue** tab and backend (`review.py`) to adjudicate disputes (`HUMAN_RESOLVE`), verify flagged dependents (`HUMAN_VERIFY`), or re-anchor `depends_on` edges (`HUMAN_REANCHOR`)—plus logical `dependency_keys` so claims ingested *before* their upstream exists still wire up automatically.
3. **Two-Point Time-Diff Audit View (Phase 2)**: Added a **Compare Dates** tab (`diffing.py`) showing every world-time decision and snapshot delta between `Date A` and `Date B`, exportable to CSV and Markdown.
4. **Cross-Entity Compatibility Constraints (Phase 3)**: Added declarative rules (`constraints.py`, e.g. `BillingAPI.supported_python >= ServerA.python_version`) that raise deduplicated `CONSTRAINT_ALERT`s when an upgrade breaks compatibility and auto-clear when fixed.
5. **FastAPI REST + Official MCP Server (Phase 4)**: Exposed `/ingest`, `/ingest/batch`, `/retrieve`, `/review-alerts`, `/review/resolve`, and `/diff` via FastAPI (`api.py`), alongside an MCP server (`mcp_server.py`) giving agents read/ingest/alert tools while keeping dispute resolution human-only.
6. **Idempotent Engineering Connectors (Phase 5)**: Built parsers and a CLI (`memorymesh.connectors.cli`) for **Terraform** (`.tfstate` & `.tf` -> zero-LLM pre-structured claims), **GitHub PRs**, **Jira**, and **Slack**, with SHA-256 deduplication in `connector_runs`.
7. **Non-Destructive Epoch Consolidation (Phase 6)**: Summarizes aged historical chains into `epoch_summaries` (`consolidate(dry_run=...)`) without deleting a single node or changing `as_of` retrieval or benchmark accuracy.

**Real Problems I Faced While Building v2:**
- **MCP SDK v2 breaking rename**: `mcp 2.3.0` removed `mcp.server.fastmcp.FastMCP` in favor of `mcp.server.mcpserver.MCPServer`, which we caught immediately by verifying imports before writing the server.
- **`python-hcl2` literal quotes & context precedence**: Parsing `.tf` HCL files preserved literal string quotes (`'"ServerB"'`), and `.tfstate` workspace defaults (`prod`) initially overrode explicit `Environment = "global"` tags—causing Terraform to `COEXIST` instead of `REPLACE` a conflicting Slack message until we fixed quote stripping and context precedence.
- **Consolidation reference-time trap**: Using max scenario timestamp (`May 22`) as the age baseline made a `May 10` superseded node look 12 days old (`< 30` days), yielding 0 consolidation candidates until we anchored default age checks to current time / explicit `reference_time`.

All 23 automated pytest checks pass across v1 + Phases 0–6, and the benchmark stays locked at **30/30 (100%)**.

#MemoryMesh #AIEngineering #MCP #FastAPI #KnowledgeGraph #Python #BuildInPublic

---

## MemoryMesh v3: Stress-Testing AI Memory, Fixing Real Failures & Proven Accuracy Gains

Getting **30/30 (100%)** on a friendly 47-message benchmark is great for a prototype—but in **MemoryMesh v3**, I tried to *break* my own system before calling it production-credible.

When I built a harder 14-category benchmark (`benchmark_v2`: 168 messages, 140 questions across `dev` and a SHA-256 locked `test` split with paraphrased entities, near-duplicate services like `ServerEast`/`ServerWest`, compound statements, noisy distractors, `15 minutes` vs `900s` unit mismatches, out-of-order updates, and unanswerable questions), my existing **v2 engine collapsed from 100% down to 19/70 (27.1%)** with an **18.6% staleness error**!

Across an 8-phase engineering & evaluation overhaul (**Phases 0–8**), **MemoryMesh v3** climbed from **27.1% -> 90.0% on `dev`** and hit **64/70 (91.4%) on the locked `test` split**—outperforming a Strong RAG baseline (`BM25 + Dense + Cross-Encoder Reranker + Metadata Filter`, **14/70 / 20.0%**) and Naive RAG (**12/70 / 17.1%**) while keeping the original `legacy_v1` benchmark frozen at **30/30 (100%)**.

**What changed in MemoryMesh v3:**
1. **Reproducible Evaluation Harness & Locked Splits (`eval/`)**: Added Extraction F1, Decision Accuracy, Hit@5, MRR, Abstention Accuracy, Staleness Error, p50/p95 latency, plus a split guard enforcing SHA-256 verification so we never tune against the locked `test` set.
2. **Hybrid Retrieval + Persistent SQLite Embeddings + Cross-Encoder (`memorymesh/retrieval/`)**: Replaced brute-force scans with persisted float32 SQLite embeddings (`schema v5`) fused with BM25 via RRF and reranked by `cross-encoder/ms-marco-MiniLM-L-6-v2`—verified at **5,000+ nodes** within sub-second latency.
3. **Token-Diff Entity Guard (`memorymesh/normalizer.py`)**: Replaced the naive single-letter suffix hack with qualifier token diffs (`east` vs `west`, `alpha` vs `beta`, `prime` vs `spare`) so `ServerEast` and `ServerWest` never silently collapse.
4. **Canonicalization, Multi-Claim Extraction & Consensus (`canonicalizer.py`, `policies.py`)**: Normalized durations (`15 minutes == 900s`), SemVer, and dates; split multi-claim messages (`Extraction F1: 0.242 -> 0.886`, `Decision Acc: 67.9% -> 95.2%`); filtered noisy chatter (`REJECT` log); and added per-attribute policies (`latest_wins`, `append_history`, `coexist_by_context`).
5. **Grounded Ask UI + Hallucination Guard (`answering.py`, `app.py`)**: Synthesizes answers with inline citations, explicit `disputed` reporting, `unknown` abstention (**90.0% abstention accuracy on `test`**), and a verification check rejecting ungrounded numbers/entities.
6. **Guarded Bayesian Source Reliability Learning (`reliability.py`, schema v6)**: Learns `Beta(alpha, beta)` source reliability posteriors from human Review Queue adjudications—guarded by cold-start thresholds and per-step delta caps.
7. **Public LongMemEval Subset Check (`eval/adapters/longmemeval.py`)**: Evaluated a seeded 16-episode sample of real open-domain `LongMemEval` chats offline (`Strong RAG 31.2%` vs `MemoryMesh 0%` with **93.8% clean abstention**)—transparently documenting where MemoryMesh's offline technical extractor stops and LLM extraction is required.

**Ablations & Real Engineering Lessons (`benchmark_v2/dev`):**
- Removing **Multi-Claim Splitting** dropped accuracy by **-5.7%**; switching back to **BM25-only** dropped **-5.7%**; reverting to the **Legacy Suffix Guard** dropped **-4.3%**; turning off **Value Canonicalization** dropped **-4.3%**; and disabling **Answer Synthesis** cut abstention accuracy from **80% -> 60%** while doubling staleness error.
- **Hidden bug caught by ablations**: Early eval runs muted `data/extraction_cache.json` directly on shared runs until we isolated temp cache copies per `MemoryMeshSystem` instance—making every ablation cleanly reproducible.

Still 100% local, zero paid APIs required, and verifiable end-to-end with one command.

#MemoryMesh #AIEngineering #RAG #Evaluation #KnowledgeGraph #Python #BuildInPublic

---

## MemoryMesh v3.1: Catching My Own Evaluator Bug, Expanding to 400 World-Split Questions & Building a Fair RAG Reader Baseline

Sometimes the most valuable engineering step isn't adding a shiny new feature—it's auditing why your baseline lost by *too much*.

When I reviewed **MemoryMesh v3**'s first benchmark results (`91.4%` vs `20.0%` for `StrongRAG`), one red flag jumped out immediately: how did a BM25 + Dense + Cross-Encoder baseline score `Hit@5 = 27.7%` and `QA = 20.0%` when it literally had the right documents?

An automated failure audit (`scripts/audit_dev_failures.py`) revealed a **silent regex bug in `eval/metrics.py`**: `(?![a-z0-9.])` rejected trailing sentence periods (`"PostgreSQL 16."`, `"5671."`) when grading raw RAG chunks! Once fixed, `StrongRAG`'s true score on `benchmark_v2/dev` jumped from `20.0%` to **47/70 (67.1%)** (`Hit@5 90.8%`).

So in **MemoryMesh v3.1**, I raised the bar on every front:
1. **Honest Baseline + Fair Reader (`StrongRAGReader`)**: Built an explicit timestamp-, reliability-, and conflict-aware reader over `StrongRAG`'s top-5 retrieved chunks (`strong_rag_reader`), so graph answers compete against an intelligent RAG synthesis pipeline—not bare chunk dumps.
2. **Expanded 400-Question `benchmark_v3` Split Strictly by World**: Authored `1,306` messages and `400` questions (`200 dev` across 4 worlds / `200` SHA-256 locked `test` across **5 completely fresh worlds**, `15` categories including **520-message enterprise `stress_scale` worlds**) with zero entity or template leakage and **95% Wilson confidence intervals**.
3. **Targeted Extraction, Scale & Abstention Fixes (Tuned Strictly on `dev`)**: Fixed verb-before-attribute parsing (`updated metrics port to 9200`), region context isolation (`us-east`/`eu-west`), noisy suffix stripping (`for legacy tests`), an **entity-indexed retrieval safety net** for large (`>40`-node) graphs, and stronger `unknown` abstention (`ABSTENTION_MIN_CONFIDENCE`).
4. **Free Multi-Provider Gemini → Groq Router (`llm_router.py`)**: Added `.env`-aware rate-limited failover (`gemini-2.5-flash` -> `gemini-2.5-flash-lite` -> `llama-3.3-70b-versatile` -> `llama-3.1-8b-instant`), batched claim extraction, content-hash resumable JSON caching, and guarded borderline entity adjudication—while keeping 100% deterministic offline operation when no API keys are set.

**Verified Locked `benchmark_v3/test` Results (200 Unseen Questions Across 5 Worlds — Offline Mode):**
- **MemoryMesh v3.1:** **188/200 (94.0%) [89.8–96.5%]** · Abstention **97.7%** · Staleness **2.5%** · Extraction F1 **0.993** · Decision Acc **99.3%**
- **Strong RAG Reader:** **123/200 (61.5%) [54.6–68.0%]** · Abstention **9.1%** · Staleness **4.0%**
- **Strong RAG (raw chunks):** **106/200 (53.0%) [46.1–59.8%]**
- **Naive RAG:** **101/200 (50.5%) [43.6–57.4%]** · **BM25 Only:** **75/200 (37.5%)**
- On the **520-message `stress_scale` world**: **MemoryMesh 39/40 (97.5%)** vs **Strong RAG Reader 18/40 (45.0%)**!

Plus full transparency on **50 LongMemEval open-domain chat instances** (`seed=42`, offline): Strong RAG Reader **32.0%**, MemoryMesh offline deterministic rules **0.0%** with **92.0% clean abstention**—proving exactly where deterministic engineering extractors end and LLM-routed extraction takes over.

#AIEngineering #RAG #Evaluation #MemorySystems #BuildInPublic #Python #KnowledgeGraph

