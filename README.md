<div align="center">

<h1>MemoryMesh</h1>

### Conflict-aware, time-aware memory infrastructure for AI systems

Turn evolving engineering updates, telemetry, and docs into grounded answers with explicit `[valid_from, valid_to]` intervals,<br />
deterministic supersession rules, safe abstention, and human-in-the-loop dispute governance.

<br />

[![Live Demo](https://img.shields.io/badge/live%20demo-memory--mesh--weld.vercel.app-00c7f2?style=flat&logo=vercel&logoColor=white)](https://memory-mesh-weld.vercel.app/)
[![CI](https://github.com/kanishkbisht10/MemoryMesh/actions/workflows/ci.yml/badge.svg)](https://github.com/kanishkbisht10/MemoryMesh/actions/workflows/ci.yml)
[![Locked Benchmark](https://img.shields.io/badge/benchmark__v3%20test-94.0%25%20(188%2F200)-198038)](#benchmarks)
[![Stress Scale](https://img.shields.io/badge/stress__scale-97.5%25%20(39%2F40)-121620)](#benchmarks)
[![Release](https://img.shields.io/badge/version-v3.1.0-0f62fe)](CHANGELOG.md)
<br />
[![Python](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)](requirements.txt)
[![React](https://img.shields.io/badge/react-19%20%2B%20vite-149eca?logo=react&logoColor=white)](frontend/package.json)
[![Backend](https://img.shields.io/badge/backend-FastAPI%20%2B%20SQLite%20WAL-009688)](memorymesh/api.py)
[![Cloud AI](https://img.shields.io/badge/cloud%20ai-Jina%20%2B%20Gemini%20%2B%20Groq-7c3aed)](#model-providers--retrieval)
[![MCP Server](https://img.shields.io/badge/protocol-MCP-111827)](#use-from-mcp-clients)

<br />

[**Try it live**](https://memory-mesh-weld.vercel.app/) · [**Watch the demo**](#demo-video) · [Capabilities](#core-capabilities) · [Benchmarks](#benchmarks) · [Architecture](#architecture) · [Get started](#get-started) · [MCP](#use-from-mcp-clients) · [Configuration](#configuration) · [Deploy](#deployment)

</div>

## Demo Video

<div align="center">

<a href="docs/demo/MemoryMesh_Hackathon_Demo.mp4">
  <img src="docs/demo/demo-preview.gif" alt="MemoryMesh 1080p walkthrough preview (click to watch full MP4)" width="860" />
</a>

<br />

<sub><b>1:44 Full HD Walkthrough (1080p, subtitles &amp; audio)</b> — click the preview above or open <a href="docs/demo/MemoryMesh_Hackathon_Demo.mp4"><code>MemoryMesh_Hackathon_Demo.mp4</code></a> and <a href="docs/demo/MemoryMesh_Hackathon_Demo.srt"><code>MemoryMesh_Hackathon_Demo.srt</code></a>.</sub>

</div>

<br />

> [!TIP]
> **Explore immediately in your browser — zero setup required.** [`memory-mesh-weld.vercel.app`](https://memory-mesh-weld.vercel.app/) opens directly into the seeded workspace backed by FastAPI on Render. Query **Current** state, run **As-Of** time travel, inspect **Time-Diff** evolution snapshots, trace the **Provenance Graph**, and audit conflicts in the **Review Queue**. Public demo mode runs read-only (`DEMO_MODE=true`) to preserve shared workspace integrity.

## Contents

- [Why MemoryMesh?](#why-memorymesh)
- [Core Capabilities](#core-capabilities)
- [Benchmarks](#benchmarks)
- [Architecture](#architecture)
- [How It Compares](#how-it-compares)
- [Get Started](#get-started)
- [Model Providers & Retrieval](#model-providers--retrieval)
- [Use from MCP Clients](#use-from-mcp-clients)
- [Configuration](#configuration)
- [Security & Demo Safeguards](#security--demo-safeguards)
- [Development & Repository Layout](#development--repository-layout)
- [Deployment](#deployment)

## Why MemoryMesh?

Most RAG pipelines treat memory as an append-only pile of similar chunks. When systems evolve—services upgrade, ports migrate, incidents override Slack notes—naive retrieval serves stale contradictions without knowing which claim still holds. MemoryMesh models state transitions explicitly so every answer knows **what is true, when it was true, why it won, and whether it is contested**.

| | |
|---|---|
| **Temporal validity intervals** | Every extracted fact carries `[valid_from, valid_to]` bounds and transitions deterministically via `REPLACE`, `MODIFY`, `COEXIST`, `REJECT`, or `DISPUTED`—preventing old releases from leaking into current answers. |
| **Conflict-first epistemics** | When equal-authority sources contradict without superseding precedence, MemoryMesh refuses to guess silently: it marks the belief `DISPUTED`, surfaces `CITES BOTH SIDES`, and routes it to human review. |
| **Point-in-time & diff auditing** | Built-in `as_of` time travel reconstructs historical state at any timestamp, while **Time-Diff** summarizes every belief added or changed between two operational dates. |
| **Zero-GPU hybrid runtime** | Combines BM25 lexical search with hosted Jina embeddings/reranking and rate-limited Gemini → Groq routing (`FreeLLMRouter`), while remaining 100% deterministically runnable offline on SQLite WAL + NetworkX. |

## Core Capabilities

| Capability | How It Works | Surface |
|---|---|---|
| **Grounded Q&A & Citations** | Hybrid retrieval + deterministic verifier returns a typed verdict (`CURRENT`, `HISTORICAL`, `DISPUTED`, `UNKNOWN`) alongside calibrated confidence, verified citations, and candidate scores. | Workbench (`Ask`) |
| **As-Of Time Travel** | Queries filter claims strictly against `[valid_from, valid_to]` at the requested timestamp, isolating past deployments or configs without future leakage. | Workbench (`As-Of`) |
| **Safe Abstention** | Enforces citation & confidence floors (`ABSTENTION_MIN_CONFIDENCE`); queries with zero grounded evidence return `UNKNOWN` (`0%`) instead of hallucinating (`97.7%` abstention on locked test). | Answering engine |
| **World-Time Snapshot Diff** | Compares active beliefs between two dates (e.g. `2026-01-15 -> 2026-06-01`), auditing every newly introduced or superseded decision. | Workbench (`Time-Diff`) |
| **Equal-Authority Governance** | Flags contested claims (`needs_review`) inside an operational review queue where reviewers inspect competing evidence and resolve disputes with **Win** / **Verify** controls. | Governance (`Review Queue`) |
| **Interactive Provenance Graph** | Models entities, attributes, values, supersession links, and conflict edges inside NetworkX backed by SQLite WAL for one-click lineage inspection. | Graph explorer |
| **Unit, Entity & Scope Normalization** | Normalizes unit formats (e.g. `15m == 900s`), near-duplicate entity aliases, regional contexts (`us-east` / `eu-west`), and multi-claim sentences prior to decisioning. | Ingestion pipeline |
| **Engineering Connectors & MCP** | Normalizes live or fixture updates from GitHub PRs, Jira issues, Slack threads, and Terraform state/configs, plus native Model Context Protocol tooling. | `connectors/` & `mcp_server.py` |

## Benchmarks

MemoryMesh is evaluated on `benchmark_v3`—a world-split suite of **400 questions** (`1,306` messages across `15` challenging categories including `520`-message `stress_scale` worlds) with zero entity or template overlap between `dev` (200q) and SHA-256 locked `test` (200q). Full reproducible artifacts live in [`eval/reports/`](eval/reports/benchmark_v3_test_comparison.md).

| System | Dataset / Split | QA Accuracy (95% CI) | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **MemoryMesh v3** | `benchmark_v3/test` | **188/200 (94.0%)** `[89.8–96.5%]` | **97.7%** | **2.5%** | 87.1% | **0.856** | **0.993** | **99.3%** | 464.87 |
| Strong RAG Reader | `benchmark_v3/test` | 123/200 (61.5%) `[54.6–68.0%]` | 9.1% | 4.0% | 85.3% | 0.743 | — | — | 129.79 |
| Strong RAG | `benchmark_v3/test` | 106/200 (53.0%) `[46.1–59.8%]` | 0.0% | 9.5% | 85.3% | 0.743 | — | — | 132.06 |
| Naive RAG | `benchmark_v3/test` | 101/200 (50.5%) `[43.6–57.4%]` | 0.0% | 19.0% | **90.2%** | 0.747 | — | — | 15.40 |
| Hybrid RAG | `benchmark_v3/test` | 82/200 (41.0%) `[34.4–47.9%]` | 0.0% | 23.0% | 87.1% | 0.671 | — | — | 15.28 |
| BM25 | `benchmark_v3/test` | 75/200 (37.5%) `[31.1–44.4%]` | 0.0% | 22.0% | 84.0% | 0.619 | — | — | 0.18 |

**Locked test highlights:** `100.0%` on `unanswerable_disputed` (`29/29`), `context_coexist` (`15/15`), `near_duplicate_entities` (`12/12`), `multi_claim` (`9/9`), `unit_format_variants` (`7/7`), `dependency_constraint` (`5/5`), `equal_reliability_dispute` (`4/4`), `out_of_order` (`3/3`), and **`97.5%` (`39/40`) on 520-message `stress_scale`** vs. `45.0%` (`18/40`) for Strong RAG Reader. The frozen `legacy_v1` regression gate remains `30/30`.

<details>
<summary><b>Component Ablation Study (<code>benchmark_v3/dev</code>, 200 questions)</b></summary>

<br />

Measured directly in [`eval/reports/ablations_benchmark_v3_dev.md`](eval/reports/ablations_benchmark_v3_dev.md):

| Variant | QA Correct | Accuracy | Delta vs. Full | Abstention | Hit@5 | MRR | Extraction F1 | Decision Acc |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Full v3 (all flags default)** | **195/200** | **97.5%** | `+0.0%` | **100.0%** | **90.2%** | 0.886 | **0.975** | **100.0%** |
| No Cross-Encoder Reranker (hybrid) | 194/200 | 97.0% | `-0.5%` | 100.0% | 89.6% | 0.871 | 0.975 | 100.0% |
| Legacy Suffix Entity Guard | 185/200 | 92.5% | `-5.0%` | 100.0% | 90.2% | 0.872 | 0.975 | 99.6% |
| No Value Canonicalizer | 185/200 | 92.5% | `-5.0%` | 100.0% | 85.8% | 0.837 | 0.975 | 98.9% |
| No Multi-Claim Splitting | 183/200 | 91.5% | `-6.0%` | 100.0% | 83.1% | 0.815 | 0.951 | 98.2% |
| BM25 Only | 178/200 | 89.0% | `-8.5%` | 100.0% | 81.4% | 0.780 | 0.975 | 100.0% |
| No Answer Synthesis | 177/200 | 88.5% | `-9.0%` | 51.7% | 90.2% | 0.886 | 0.975 | 100.0% |

</details>

## Architecture

### Decision & Verification Pipeline

Every incoming statement is decomposed into canonicalized atomic assertions, checked against current memory for equivalence, temporal supersession, scope partitioning, or NLI contradiction, and persisted with provenance edges before any answer synthesis executes.

```mermaid
flowchart LR
    M(["Incoming update"]) --> E["Extract atomic claims"]
    E --> N["Canonicalize entities,<br/>units & regional scope"]
    N --> R["Temporal hybrid retrieval<br/>BM25 + Jina"]
    R --> D{"Decision engine"}
    D -->|Newer authoritative evidence| REP["REPLACE<br/>close old valid_to"]
    D -->|Refines existing claim| MOD["MODIFY<br/>update bounds"]
    D -->|Scoped distinction| COX["COEXIST<br/>scoped truth"]
    D -->|Low-trust contradiction| REJ["REJECT"]
    D -->|Equal-authority clash| DIS["DISPUTED<br/>flag for review"]
    REP & MOD & COX & DIS --> DB[("SQLite WAL +<br/>NetworkX graph")]
    DB --> SYN["Grounded synthesizer<br/>CURRENT · HISTORICAL · DISPUTED · UNKNOWN"]
    SYN --> ANS(["Cited answer + confidence"])
```

### Production Cloud Topology

```mermaid
flowchart LR
    B(["Browser"]) -->|HTTPS| V["Vercel CDN<br/>React 19 + TypeScript + Vite"]
    V -->|Typed REST API| API["FastAPI on Render<br/>DEMO_MODE + Rate Limiting"]
    API --> SVC["MemoryService"]
    SVC --> ST[("SQLite WAL<br/>facts, decisions, reviews")]
    SVC --> KG["NetworkX<br/>provenance graph"]
    SVC --> RET["Hybrid Retriever<br/>BM25 + Jina AI"]
    SVC --> LLM["FreeLLMRouter<br/>Gemini to Groq failover"]
```

### Pipeline Stages

1. **Ingest** structured or natural-language messages into atomic subject–attribute–value claims.
2. **Normalize** units (`15m` → `900s`), aliases, dependency constraints, and environment/region qualifiers.
3. **Retrieve** relevant active and historical facts via BM25 + semantic embeddings/reranking with `as_of` filtering.
4. **Decide** deterministic state transitions (`REPLACE`, `MODIFY`, `COEXIST`, `REJECT`, `DISPUTED`).
5. **Persist** validity intervals, source reliability metadata, decision trails, provenance edges, and review alerts.
6. **Synthesize** grounded answers citing exact evidence or safely abstaining when support is insufficient.

### Tech Stack

| Layer | Technology | Role |
|---|---|---|
| **Web Frontend** | React 19, TypeScript, Vite, Tailwind CSS | Interactive Workbench (`Ask`, `As-Of`, `Ingest`, `Time-Diff`), Architecture DAG, Graph, Review Queue, Benchmarks |
| **API Runtime** | FastAPI, Uvicorn, Pydantic | Typed REST endpoints (`/ask`, `/ingest`, `/diff`, `/graph`, `/review`, `/health`), CORS, rate limiting |
| **Persistence & Graph** | SQLite WAL, NetworkX | Temporal fact intervals, decision history, schema versioning (`PRAGMA user_version`), provenance lineage |
| **Hybrid Retrieval** | BM25 + Jina AI APIs | Lexical recall (`BM25`), semantic embeddings (`jina-embeddings-v3`), multilingual reranking (`jina-reranker-v2-base-multilingual`) |
| **Reasoning Router** | Google Gemini + Groq (`FreeLLMRouter`) | Cached LLM claim extraction, borderline entity merge adjudication, and NLI conflict resolution |
| **Hosting & CI** | Vercel, Render, GitHub Actions, Docker | Static SPA edge hosting, managed FastAPI API service, multi-arch `amd64`/`arm64` builds & pytest CI |

## How It Compares

| Capability | Typical Vector RAG | Chat History | MemoryMesh |
|---|---|---|---|
| **Changing truth over time** | Returns stale historical chunks alongside current ones | Implicit, fragile recency bias | **Explicit `[valid_from, valid_to]` intervals & supersession** |
| **Contradictory sources** | Concatenates conflicting passages silently | Overwrites silently | **`DISPUTED` verdict citing both sides + Review Queue** |
| **Explainability & audit** | Raw text similarity scores | None | **Citations, retrieval candidates, provenance graph, decision log** |
| **Historical `as-of` queries** | Custom metadata filtering | Not supported | **Built-in temporal time travel & cross-date `Time-Diff`** |
| **Unknown entity handling** | Frequently hallucinates plausible text | Frequently hallucinates | **Calibrated `UNKNOWN` abstention (`97.7%` on locked test)** |
| **Infrastructure footprint** | Vector DB + GPU inference | Stateless / vendor locked | **Zero-GPU hosted APIs + lightweight SQLite WAL** |

## Get Started

### Option 1 — Run from Source

Requires Python `3.11+` and Node.js `20+`.

```powershell
git clone https://github.com/kanishkbisht10/MemoryMesh.git
cd MemoryMesh

python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
npm --prefix frontend ci

Copy-Item .env.example .env
```

Optional API keys in `.env` enable live cloud extraction and semantic reranking (MemoryMesh runs cleanly offline deterministically when omitted):

```text
JINA_API_KEY=...
GEMINI_API_KEY=...
GROQ_API_KEY=...
```

Build the frontend and start the FastAPI server (`http://127.0.0.1:8000`):

```powershell
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m memorymesh.api
```

### Option 2 — Docker Compose

```bash
cp .env.example .env
docker compose up -d --build
```

## Model Providers & Retrieval

MemoryMesh prioritizes predictable latency and free-tier resilience through `FreeLLMRouter` and cached extraction (`data/extraction_cache.json`):

- **Semantic Retrieval & Reranking:** `Jina AI` (`jina-embeddings-v3` and `jina-reranker-v2-base-multilingual`), paired with local lexical `BM25` scoring.
- **Claim Extraction & Conflict Reasoning:** Per-provider `RPM`/`RPD` sliding-window throttling and exponential backoff failover from **Google Gemini** → **Groq**.
- **Deterministic Offline Fallback:** All retrieval, canonicalization, unit normalization, constraint checks, and answering run cleanly offline when `NO_ML_MODE=true` or keys are unset.

## Use from MCP Clients

MemoryMesh ships a stdio **Model Context Protocol (MCP)** server in [`memorymesh/mcp_server.py`](memorymesh/mcp_server.py) wrapping `MemoryService` for Claude Code, Claude Desktop, and Cursor (`examples/mcp_client_config.json`):

```json
{
  "mcpServers": {
    "memorymesh": {
      "command": "/path/to/MemoryMesh/.venv/bin/python",
      "args": ["-m", "memorymesh.mcp_server"],
      "cwd": "/path/to/MemoryMesh"
    }
  }
}
```

| Exposed MCP Tool | Purpose | Governance Boundary |
|---|---|---|
| `ingest_memory` | Extracts & ingests timestamped statements with source metadata | Routes Equal-Authority clashes to review |
| `retrieve_memory` | Retrieves ranked memories with optional `as_of`, `context`, and `top_k` | Returns validity windows & provenance |
| `get_review_alerts` | Lists open dispute items & cross-entity constraint alerts | Read-only (dispute resolution remains REST-only) |

## Configuration

All runtime environment settings are defined in [`.env.example`](.env.example).

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` / `GROQ_API_KEY` | empty | Optional free-tier keys for `FreeLLMRouter` extraction & NLI |
| `JINA_API_KEY` | empty | Hosted Jina semantic embeddings and multilingual reranking |
| `JINA_EMBEDDING_MODEL` | `jina-embeddings-v3` | Hosted embedding model identifier |
| `JINA_RERANK_MODEL` | `jina-reranker-v2-base-multilingual` | Hosted cross-encoder reranker identifier |
| `API_KEY` | empty | API write-protection token (`X-API-Key` / `MEMORYMESH_API_KEY`) |
| `DEMO_MODE` | `false` | Seeds read-only `DEMO_DB_PATH` and blocks unauthenticated writes (`403`) |
| `NO_ML_MODE` / `LITE_MODE` | `true` / `false` | Disables heavy local PyTorch weights for constrained/free-tier hosting |
| `DB_PATH` / `DEMO_DB_PATH` | `/app/data/memorymesh.db` | Persistent SQLite WAL database & read-only seed path |
| `ALLOWED_ORIGINS` | `http://127.0.0.1:8000,...` | Explicit CORS origins when frontend runs on a separate domain |
| `RATE_LIMIT_RPM` / `MAX_REQUEST_BYTES` | `60` / `1048576` | Per-IP rate limit and 1 MB JSON payload protection |

## Security & Demo Safeguards

- **Read-Only Public Demo Isolation:** When `DEMO_MODE=true`, the service initializes from a seeded database (`DEMO_DB_PATH`) and returns `403` on unauthenticated state mutations (`/ingest`, review adjudication) unless authorized via `API_KEY`.
- **Governance Separation in MCP:** Agents connected over MCP can ingest claims, query state, and read alerts, while human dispute resolution stays strictly isolated to explicit REST governance endpoints.
- **Request & Origin Hardening:** Built-in per-IP rate limiting (`RATE_LIMIT_RPM`), `1 MB` payload caps (`MAX_REQUEST_BYTES`), strict CORS origin allowlisting (`ALLOWED_ORIGINS` / `ALLOWED_ORIGIN_REGEX`), and local fake-key isolation in tests.

## Development & Repository Layout

Run the verification suite and TypeScript/Vite production checks locally:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
npm --prefix frontend run build
```

GitHub Actions (`.github/workflows/ci.yml`) runs `pytest -v`, frontend `npm ci && npm run build`, and multi-arch Docker builds (`linux/amd64`, `linux/arm64`) on pushes and pull requests to `main`.

```text
memorymesh/            Core Python package (service orchestration, FastAPI REST API, MCP server,
                       extractor, canonicalizer, normalizer, decision engine, constraints, answering)
  ├─ baselines/        Comparable BM25, Naive RAG, Hybrid RAG, Strong RAG, and Strong RAG Reader systems
  ├─ connectors/       GitHub PR, Jira, Slack, Terraform, and CLI fixture connectors
  └─ retrieval/        BM25 index, dense embedding store, and hosted/local rerankers
frontend/              React 19 + TypeScript + Vite SPA (Workbench, DAG, Case Explorer, Graph, Review, Benchmarks)
eval/                  Locked world-split benchmark datasets (v1/v2/v3), LongMemEval subset, evaluation reports
scripts/               Benchmark generators, locked test runners, ablation harness, smoke test, RAM profiler
tests/                 Unit, phase, integration, CORS, demo-guard, and frontend API test suites
examples/              Ready-to-use Python client, cURL demo scripts, and MCP client configuration
data/                  Seeded SQLite demo DB, domain constraints, fixtures, and cached extractions
docs/demo/             Full HD demo walkthrough MP4, synchronized SRT subtitles, and README preview GIF
```

## Deployment

| Target | Stack | Notes | Guide |
|---|---|---|---|
| **Vercel + Render** *(live demo)* | React SPA on Vercel + FastAPI on Render | Hosted API-only inference (`DEMO_MODE=true`, `NO_ML_MODE=true`), Jina/Gemini/Groq cloud routing | `VITE_API_BASE_URL` + Render env |
| **Oracle Cloud Always Free ARM / VPS** | Docker Compose + Caddy Automatic HTTPS | Full persistent NVMe block storage and local container deployment | [`DEPLOY.md`](DEPLOY.md) |

See [`DEPLOY.md`](DEPLOY.md) for measured RAM footprints across full (`1,490.2 MB`) vs. lite (`570.0 MB`) modes, Caddy TLS setup, and backup scripts.

---

<div align="center">

[**Open Live App**](https://memory-mesh-weld.vercel.app/) · [**API Health Check**](https://memorymesh-ov98.onrender.com/health) · [**Evaluation Reports**](eval/reports/benchmark_v3_test_comparison.md) · [**Deployment Guide**](DEPLOY.md) · [**Changelog**](CHANGELOG.md)

</div>
