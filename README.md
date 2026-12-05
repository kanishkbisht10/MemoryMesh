# MemoryMesh

<p align="center"><strong>Conflict-aware, time-aware memory for AI systems.</strong><br />MemoryMesh turns changing information into grounded answers with provenance, validity windows, and human review.</p>

<p align="center">
  <a href="https://memory-mesh-weld.vercel.app/"><img src="https://img.shields.io/badge/Live%20Demo-Open%20App-00c7f2?style=for-the-badge" alt="Open live demo" /></a>
  <img src="https://img.shields.io/badge/Backend-FastAPI-009688?style=for-the-badge" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Frontend-React%20%2B%20Vite-646cff?style=for-the-badge" alt="React and Vite" />
  <img src="https://img.shields.io/badge/Cloud%20AI-Jina%20%2B%20Gemini%20%2B%20Groq-7c3aed?style=for-the-badge" alt="Cloud AI providers" />
</p>

## Demo Video

<p align="center">
  <a href="docs/demo/MemoryMesh_Hackathon_Demo.mp4">
    <img src="docs/demo/demo-preview.gif" alt="MemoryMesh 1080p Hackathon Demo Preview (click to open full MP4)" width="820" />
  </a>
  <br />
  <sub><em>Animated highlight preview — click the player above to open the Full HD (1080p, 1:44) narrated &amp; subtitled walkthrough with background music.</em></sub>
</p>

- **Full HD Demo Video (MP4, 1080p, 1:44):** [Watch / Download `MemoryMesh_Hackathon_Demo.mp4`](docs/demo/MemoryMesh_Hackathon_Demo.mp4)
- **Subtitles (SRT):** [`MemoryMesh_Hackathon_Demo.srt`](docs/demo/MemoryMesh_Hackathon_Demo.srt)
- **Live Deployed App:** [https://memory-mesh-weld.vercel.app/](https://memory-mesh-weld.vercel.app/)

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

### Feature Screenshots & How It Works

#### 1. Live Deployed Workspace & Backend Connection
![MemoryMesh Live Workspace & Hero](docs/screenshots/01-hero-workbench.png)
- **How it works:** The React + Vite frontend hosted on Vercel connects directly to the deployed FastAPI backend (`FastAPI live` indicator) and opens into the interactive **Ask & As-Of** workbench with zero local setup required.

---

#### 2. Grounded Current Q&A & Retrieval Citations
![Grounded Current Q&A and Verified Citations](docs/screenshots/02-grounded-qa-citations.png)
- **How it works:** Queries run through MemoryMesh's hybrid retrieval and deterministic verifier, returning a `CURRENT` verdict with explicit confidence (`99%`), **Verified Citations**, and ranked **Retrieval Candidates** (`1.29`, `0.80`, `0.78`) showing why each claim won.

---

#### 3. Temporal `As-Of` Time Travel
![Temporal As-Of Time Travel Query](docs/screenshots/03-as-of-time-travel.png)
- **How it works:** Every stored fact carries a `[valid_from, valid_to]` interval. Setting `AS-OF 2026-01-20` filters the memory state back to that exact date, returning the `HISTORICAL` verdict (`Python 3.10`, `97% confidence`) valid over `2026-01-10 -> 2026-03-01` rather than leaking newer facts.

---

#### 4. Safe Abstention on Unknown Entities
![Safe Abstention on Unknown Query](docs/screenshots/04-safe-abstention.png)
- **How it works:** When a query asks about an entity with no grounded evidence in memory (e.g., `QuantumProxy`), MemoryMesh refuses to hallucinate—returning an `UNKNOWN` verdict at `0% confidence` with `"Abstained cleanly – zero matching citations."`

---

#### 5. Structured Claim Ingestion & Public Demo Guard
![Ingest Claim Tab and Read-Only Guard](docs/screenshots/05-ingest-demo-guard.png)
- **How it works:** The **Ingest Claim** workflow accepts timestamped updates (such as `OrderQueue port updated to 5679 in prod.`) to extract entities, units, and validity updates, while enforcing a read-only protection guard (`Public demo mode is read-only`) on the shared hackathon deployment.

---

#### 6. World-Time Snapshot Diff (`Time-Diff`)
![Time-Diff Snapshot Comparison](docs/screenshots/06-time-diff-audit.png)
- **How it works:** Selecting two dates (e.g., `2026-01-15 -> 2026-06-01`) diffs active beliefs across time so teams can audit what evolved (`48 decisions · 1 changed · 26 added`) without manually scanning logs.

---

#### 7. Deterministic Verification Pipeline (DAG)
![End-to-End Deterministic Verification DAG](docs/screenshots/07-architecture-dag.png)
- **How it works:** Displays the live 4-stage pipeline (**Claim Extractor → Token-Diff & Units → Policy & NLI Engine → Grounded Synthesizer**) that enforces unit normalization (`15m == 900s`), precedence rules, and citation verification before answering.

---

#### 8. Equal-Authority Conflict & Dispute Walkthrough
![Equal-Authority Dispute Walkthrough](docs/screenshots/08-conflict-dispute-walkthrough.png)
- **How it works:** When equally trusted sources disagree without a superseding timestamp, MemoryMesh refuses to silently pick one—marking the answer `DISPUTED · requires review · CITES BOTH SIDES` and routing it to human governance.

---

#### 9. Interactive Provenance Graph
![Live Provenance Graph](docs/screenshots/09-provenance-graph.png)
- **How it works:** Visualizes entities, claims, supersession chains, and conflict links (`37 nodes · 19 edges` in the live workspace, e.g., inspecting `BillingAPI.sdk_dependency`) so engineers can trace exact lineage in one click.

---

#### 10. Human Review & Dispute Resolution Queue
![Human Review Queue](docs/screenshots/10-review-queue.png)
- **How it works:** Surfaces `Open Disputes (4)` and flagged conflicts (`3 review flags`) where reviewers inspect competing evidence and resolve disputes using one-click **Win** / **Verify** actions.

---

#### 11. Empirical Benchmarks & Stress World Evaluation
![Empirical Benchmarks Locked Test](docs/screenshots/11-benchmarks-locked-test.png)
- **How it works:** Reports reproducible evaluation results from the **Locked Test (200q)** suite (**`94.0%` MemoryMesh accuracy vs. `61.5%` StrongRAGReader**) alongside **`39/40`** accuracy on the 520-message stress world.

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
