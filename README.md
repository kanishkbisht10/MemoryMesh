# MemoryMesh

<p align="center"><strong>Conflict-aware, time-aware memory for AI systems.</strong><br />MemoryMesh turns changing information into grounded answers with provenance, validity windows, and human review.</p>

<p align="center">
  <a href="https://memory-mesh-weld.vercel.app/"><img src="https://img.shields.io/badge/Live%20Demo-Open%20App-00c7f2?style=for-the-badge" alt="Open live demo" /></a>
  <img src="https://img.shields.io/badge/Backend-FastAPI-009688?style=for-the-badge" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Frontend-React%20%2B%20Vite-646cff?style=for-the-badge" alt="React and Vite" />
  <img src="https://img.shields.io/badge/Cloud%20AI-Jina%20%2B%20Gemini%20%2B%20Groq-7c3aed?style=for-the-badge" alt="Cloud AI providers" />
</p>

## Why MemoryMesh?

Most RAG systems retrieve similar text. MemoryMesh answers a harder question: **what was true, when was it true, why do we believe it, and is it contested?**

```mermaid
flowchart LR
    A[Incoming update] --> B[Extract atomic claims]
    B --> C[Normalize entities + context]
    C --> D{Compare with memory}
    D -->|Newer evidence| E[REPLACE]
    D -->|Adds detail| F[MODIFY]
    D -->|Different scope| G[COEXIST]
    D -->|Conflict| H[DISPUTED]
    E & F & G & H --> I[(Temporal memory graph)]
    I --> J[Grounded answer + citations]
```

## Live Product

| Workbench | Provenance & governance |
|---|---|
| Ask current or historical questions and inspect confidence, citations, sources, and validity intervals. | Explore memory lineage, conflicts, review flags, and source reliability. |
| [Open the live demo →](https://memory-mesh-weld.vercel.app/) | [Open the graph →](https://memory-mesh-weld.vercel.app/#graph) |

> Add current product screenshots under `docs/screenshots/` after each release. This keeps the GitHub gallery aligned with the deployed UI.

## Tech Stack

| Layer | Technology | Role |
|---|---|---|
| Web app | React, TypeScript, Vite, Tailwind CSS | Workbench, graph, review queue, benchmarks |
| API | FastAPI, Uvicorn, Pydantic | Typed REST API, CORS, health checks, demo safeguards |
| Memory store | SQLite WAL, NetworkX | Temporal facts, decisions, provenance edges, review state |
| Retrieval | BM25 + hosted Jina APIs | Lexical retrieval, semantic embeddings, reranking |
| Reasoning | Gemini + Groq APIs | Claim extraction and NLI-style conflict assessment |
| Deployment | Vercel + Render | Static frontend and cloud API service |
| Quality | Pytest, locked benchmarks, GitHub Actions | Regression checks and reproducible evaluation |

## System Architecture

```mermaid
flowchart TB
    UI[React / Vite on Vercel] --> API[FastAPI on Render]
    API --> SVC[MemoryService]
    SVC --> PIPE[Claim pipeline]
    SVC --> RET[Temporal retriever]
    SVC --> GOV[Review + constraints]
    PIPE --> AI[Gemini / Groq\nextraction + NLI]
    RET --> JINA[Jina\nembeddings + reranking]
    PIPE --> DB[(SQLite WAL\ntemporal facts + edges)]
    RET --> DB
    GOV --> DB
    DB --> ANS[Grounded answer\ncitations + abstention]
    ANS --> API
```

## Working Pipeline

1. **Ingest** a message and extract atomic claims.
2. **Normalize** entities, context, units, versions, and aliases.
3. **Retrieve** relevant current and historical facts.
4. **Decide** `REPLACE`, `MODIFY`, `COEXIST`, `REJECT`, or `DISPUTED`.
5. **Persist** validity intervals, provenance edges, decisions, and review flags.
6. **Answer** with citations and a `current`, `historical`, `disputed`, or `unknown` status.

## How It Compares

| Capability | Typical vector RAG | Chat history | MemoryMesh |
|---|---:|---:|---:|
| Changing truth | Often retrieves stale chunks | Limited / manual | **Temporal validity intervals** |
| Conflicting evidence | Usually mixes evidence | Usually overwrites | **Explicit disputed state + review queue** |
| Explainability | Retrieved text only | Conversation context only | **Source, confidence, provenance, decision history** |
| “As-of” questions | Custom implementation | Rarely supported | **Built-in time travel** |
| Human governance | External workflow | Manual review | **Review flags and resolution trail** |
| Runtime | Local/vector infrastructure | Provider dependent | **Hosted APIs + lightweight SQLite** |

## Recorded Evaluation

The locked `benchmark_v3/test` report records **188/200 (94.0%)** QA accuracy for MemoryMesh versus **61.5%** for the Strong RAG Reader baseline. The frozen `legacy_v1` regression gate remains **30/30**. See [`eval/reports/`](eval/reports/) for full reports and methodology.

## Run Locally

```powershell
git clone https://github.com/kanishkbisht10/MemoryMesh.git
cd MemoryMesh
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
npm --prefix frontend ci
Copy-Item .env.example .env
```

Put your own keys in `.env`—never commit them:

```text
JINA_API_KEY=...
GEMINI_API_KEY=...
GROQ_API_KEY=...
```

```powershell
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m memorymesh.api
```

Open <http://127.0.0.1:8000>. Verify with `.\.venv\Scripts\python.exe -m pytest -v`.

## Deployment

Render environment:

```text
DEMO_MODE=true
NO_ML_MODE=true
JINA_API_KEY=...
GEMINI_API_KEY=...
GROQ_API_KEY=...
ALLOWED_ORIGINS=https://memory-mesh-weld.vercel.app
ALLOWED_ORIGIN_REGEX=https://memory-mesh-.*-alphas-projects-9b132795\.vercel\.app
```

Set `VITE_API_BASE_URL=https://memorymesh-ov98.onrender.com` in Vercel, then redeploy.

## Links

- [Live demo](https://memory-mesh-weld.vercel.app/)
- [Backend health](https://memorymesh-ov98.onrender.com/health)
- [Deployment guide](DEPLOY.md)
- [Changelog](CHANGELOG.md)
