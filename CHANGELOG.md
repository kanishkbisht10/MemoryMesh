# Changelog

## v3.1.0 — Evaluator Audit, 400-Question Benchmark v3, Fair Reader & Free LLM Router

### Added & Fixed
- **Evaluator Sentence-Period Fix & 95% Wilson CIs (`eval/metrics.py`, `eval/harness.py`, `scripts/audit_dev_failures.py`)**: Fixed trailing sentence-period rejection (`(?![a-z0-9]|\.\d)`) in `contains_term` so valid answers at sentence ends (`"PostgreSQL 16."`, `"5671."`) grade accurately across raw RAG chunks; added `wilson_ci_95` and multi-world evaluation grouping (`world_id`).
- **400-Question World-Split Benchmark (`eval/datasets/benchmark_v3/`, `scripts/generate_benchmark_v3.py`, `scripts/validate_benchmark.py`)**: Expanded from 140 to **400 questions** (`1,306` messages, `15` categories, `dev` 200q across 4 worlds / locked `test` 200q across 5 fresh worlds, including 520-message `stress_scale` worlds) with zero entity/template overlap between `dev` and SHA-256 locked `test`.
- **Fair Reader Baseline (`memorymesh/baselines/strong_rag_reader.py`)**: Added `StrongRAGReaderSystem` (`strong_rag_reader`) pairing hybrid+cross-encoder top-5 retrieval with a timestamp/source/conflict-aware answer reader (cached `FreeLLMRouter` when keys are configured, deterministic reader fallback offline).
- **Free Gemini -> Groq Router (`memorymesh/llm_router.py`, `memorymesh/config.py`, `memorymesh/normalizer.py`, `memorymesh/extractor.py`)**: Implemented `FreeLLMRouter` with `.env` auto-loading, per-provider `RPM`/`RPD` sliding-window rate limits, exponential backoff failover across free Gemini & Groq models, batched claim extraction, content-hash resumable JSON caching, JSON repair retries, cross-provider judging, and borderline entity-merge adjudication.
- **Dev-Driven Accuracy & Scale Upgrades (`memorymesh/extractor.py`, `memorymesh/retriever.py`, `memorymesh/answering.py`)**: Added verb-before-attribute parsing, `"for legacy/integration tests"` stripping, region context extraction (`us-east`/`eu-west`), SQL DB shorthand, entity-indexed retrieval safety net for large (`>40`-node) graphs, ownership/stem matching, and stricter `unknown` abstention (`ABSTENTION_MIN_CONFIDENCE`), verified with **0 regressions on `legacy_v1` (`30/30`)**.
- **50-Instance LongMemEval Check & Updated UI (`scripts/download_longmemeval_subset.py`, `app.py`)**: Expanded LongMemEval subset evaluation to `50` stratified questions offline and updated the Streamlit **📈 Evaluation** tab to display `benchmark_v3` locked test results, 95% CIs, ablations, and 50-question public subset metrics.

## v3.0.0 — Accuracy, Evaluation & Credibility Release (Phases 0–8)

### Schema Migrations (`PRAGMA user_version`)
- **v5 (Phase 2)**: Added `embeddings_cache` table (`key`, `text_hash`, `dim`, `vector` float32 BLOB) for persistent local embeddings and `idx_memories_sac` index on `(subject, attribute, context)`.
- **v6 (Phase 6)**: Added `source_reliability_stats` (`source_key`, `alpha`, `beta`, `prior_alpha`, `prior_beta`, `effective_score`, `updates_count`, `updated_at`) and `reliability_history` for guarded Bayesian reliability updates, plus `RELIABILITY_UPDATE` decision logging.

### Added Features & Evaluation Upgrades
- **Phase 0 (`eval/harness.py`, `eval/metrics.py`, `scripts/run_eval.py`)**: Unified `EvalSystem` harness measuring QA Accuracy, Abstention Accuracy, Staleness Error, Hit@5, MRR, Extraction F1, Decision Accuracy, and p50/p95 latency; split guard blocking tuning runs on locked `test`; `legacy_v1` baseline locked at `30/30`.
- **Phase 1 (`eval/datasets/benchmark_v2/`, `scripts/generate_benchmark_v2.py`, `scripts/validate_benchmark.py`)**: Created 14-category stress-test benchmark (`168` messages, `140` questions split evenly into `dev` and SHA-256 locked `test`), covering out-of-order updates, paraphrased/near-duplicate entities, multi-claim statements, distractors, unit/format variants, and unanswerable/disputed queries.
- **Phase 2 (`memorymesh/baselines/`, `memorymesh/retrieval/embedding_store.py`)**: Added fair baseline ladder (`BM25System`, `NaiveRAGSystem`, `HybridRAGSystem`, `StrongRAGSystem` with BM25+Dense+CrossEncoder+Metadata) backed by persistent SQLite embeddings.
- **Phase 3 (`memorymesh/retrieval/hybrid.py`, `memorymesh/retrieval/reranker.py`, `memorymesh/normalizer.py`)**: Upgraded retrieval to BM25 + Persistent Dense RRF + `ms-marco-MiniLM-L-6-v2` Cross-Encoder reranking (`RETRIEVAL_MODE = "hybrid_rerank"`), added token-diff entity guard (`ENTITY_GUARD = "token_diff"`) preventing near-duplicate merges (`ServerEast`/`ServerWest`), and benchmarked 5,000-node p95 retrieval latency.
- **Phase 4 (`memorymesh/canonicalizer.py`, `memorymesh/policies.py`, `memorymesh/extractor.py`, `memorymesh/decision_engine.py`)**: Added deterministic canonicalization (duration units like `15 minutes == 900s`, SemVer, dates), multi-claim splitting, distractor rejection logging, per-attribute cardinality policies (`latest_wins`, `append_history`, `coexist_by_context`), and reliability-weighted multi-source consensus.
- **Phase 5 (`memorymesh/answering.py`, `app.py`, `eval/metrics.py`)**: Added `AnswerSynthesizer` with inline citations, explicit `current`/`historical`/`disputed`/`unknown` status, `needs_review` reporting, `verify_grounded_output` hallucination guard, optional cached LLM judge fallback (`llm_judge_answer`), and Streamlit **💬 Ask** tab.
- **Phase 6 (`memorymesh/reliability.py`, `memorymesh/review.py`, `app.py`)**: Implemented Beta(`alpha`, `beta`) source reliability learner with cold-start and max-delta guards, hooked into dispute adjudications & authoritative confirmations, with interactive stats/history chart and **Reset Reliability Priors** control in **🧑‍⚖️ Review Queue**.
- **Phase 7 (`eval/adapters/longmemeval.py`, `scripts/run_public_eval.py`)**: Added schema-faithful LongMemEval adapter and evaluated a seeded 16-instance offline subset (`knowledge-update` + `temporal-reasoning`) from `xiaowu0162/longmemeval-cleaned`.
- **Phase 8 (`scripts/run_ablations.py`, `scripts/run_locked_test_eval.py`, `app.py`, `DEMO_SCRIPT.md`, `eval/reports/`)**: Ran `dev` ablations across 11 config flags, ran the single locked `benchmark_v2/test` evaluation, added **📈 Evaluation** dashboard tab with Plotly category breakdowns, and authored a 3-minute live demo script.

---

## v2.0.0 — Feature Integration Release

### Schema Migrations (`PRAGMA user_version`)
- **v1 (Phase 0 & 1)**: Added `memories.dependency_keys` (JSON), `memories.review_state` (`none` | `needs_review` | `verified`), and `review_items` table (`id`, `item_type`, `node_ids`, `status`, `created_at`, `resolved_at`, `reviewer`, `note`, `summary`). Enabled SQLite `WAL` mode, `busy_timeout=5000`, and `threading.RLock()` synchronization.
- **v2 (Phase 3)**: Added `constraints` and `constraint_alerts` tables for cross-entity compatibility rules and deduplicated alert lifecycle tracking.
- **v3 (Phase 5)**: Added `connector_runs` table storing SHA-256 payload hashes for idempotent ingestion from Terraform, GitHub, Jira, and Slack.
- **v4 (Phase 6)**: Added `memories.consolidated_into` (nullable epoch ID) and `epoch_summaries` table for non-destructive historical consolidation.

### Added Features
- **Phase 0 (`memorymesh/service.py`, `memorymesh/graph_guard.py`)**: Unified `MemoryService` facade shared across UI, REST API, MCP server, and connectors; cycle detection/prevention (`would_create_cycle`, `find_cycles`, `CYCLE_REJECTED` log); iterative `visited`-set propagation.
- **Phase 1 (`memorymesh/review.py`)**: Human-in-the-loop Review Queue (`resolve_dispute`, `verify_node`, `reanchor_dependency` logging `HUMAN_RESOLVE`, `HUMAN_VERIFY`, `HUMAN_REANCHOR`), out-of-order `dependency_keys` resolution, and Review Queue UI tab.
- **Phase 2 (`memorymesh/diffing.py`)**: World-time changelog & snapshot comparison (`diff_between`, CSV/Markdown export) and Compare Dates UI tab.
- **Phase 3 (`memorymesh/constraints.py`)**: Cross-entity compatibility rules (`version`, `number`, `equals`, `in_set`) evaluated on updates, raising and auto-clearing `CONSTRAINT_ALERT` entries, plus Constraints UI tab.
- **Phase 4 (`memorymesh/api.py`, `memorymesh/mcp_server.py`, `examples/`)**: Local-first FastAPI REST API (`/health`, `/ingest`, `/ingest/batch`, `/retrieve`, `/review-alerts`, `/review/resolve`, `/diff`) and MCP server (`ingest_memory`, `retrieve_memory`, `get_review_alerts`).
- **Phase 5 (`memorymesh/connectors/`)**: Terraform (`.tfstate` + `.tf`), GitHub, Jira, and Slack connectors plus idempotent CLI (`python -m memorymesh.connectors.cli`).
- **Phase 6 (`memorymesh/consolidation.py`)**: Non-destructive epoch consolidation (`consolidate(dry_run=...)`), Graph Health cycle count panel, and collapsible consolidated nodes in the graph view.

## v1.0.0 — 5-Day Solo Build
- Initial SQLite + NetworkX memory store, cached Gemini/Groq claim extraction, `all-MiniLM-L6-v2` + `rapidfuzz` entity normalization, hybrid rule + `nli-deberta-v3-base` relation classifier, deterministic `REPLACE`/`MODIFY`/`COEXIST`/`REJECT`/`DISPUTED` engine, `as-of` retrieval, 30-question benchmark (`30/30` vs `17/30` Naive RAG), and Streamlit UI.
