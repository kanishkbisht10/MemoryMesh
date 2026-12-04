# MemoryMesh v3 — Live 3-Minute Demo Script

Goal: Show why vector similarity alone fails on changing truth — and how **MemoryMesh v3** tracks state transitions, temporal windows, citations, abstention, and human-in-the-loop resolution.

---

## Setup Before Recording (30 seconds)
```powershell
.\.venv\Scripts\python.exe -m scripts.build_demo
.\.venv\Scripts\streamlit.exe run app.py
```

---

## Beat 1: The Problem & Grounded Ask (`0:00 – 0:45`)
1. Open the **💬 Ask** tab.
2. Query: `"What Python version does ServerA use right now?"`
   - Show the **🟢 CURRENT** badge, single settled answer (`Python 3.12`), confidence score, valid window, and exact source citation (`official_docs`).
3. Ask a completely unknown question: `"What port does QuantumProxy use right now?"`
   - Show **⚪ UNKNOWN** — MemoryMesh explicitly abstains with zero citations instead of hallucinating from unrelated chunks.

## Beat 2: Time-Travel (`As-Of`) & Comparison vs Naive RAG (`0:45 – 1:25`)
1. Use the left sidebar **As-Of Date** selector and rewind to `2026-01-20` (before ServerA's February upgrade).
2. Re-check **🔍 As-Of Query & Live Ingest**:
   - **MemoryMesh** returns `Python 3.10` (active in January, excluding future February facts).
   - **Naive Append-Only RAG** retrieves the February/latest text alongside historical chunks without temporal filtering.
3. Open **📅 Validity Timeline** and **🔀 Compare Dates** to visualize `[valid_from, valid_to]` intervals and state diffs (`CREATED`, `SUPERSEDED`, `EXPIRED`).

## Beat 3: Disputed Contradictions & Review Queue (`1:25 – 2:10`)
1. Reset **As-Of Date** to latest (`2026-06-01`).
2. In **💬 Ask**, query an equal-reliability active conflict (e.g., `"What is AuthService token expiry?"` or live-ingest two conflicting `developer` statements in **🔍 As-Of Query & Live Ingest**).
   - MemoryMesh returns **🟠 DISPUTED** with `Needs Review = Yes` and both competing values + sources cited side by side.
3. Switch to **🧑‍⚖️ Review Queue**:
   - Resolve the open dispute by picking the winning fact, adding a reviewer + note.
   - Show the **Source Reliability Learning (Beta Posteriors)** table updating and the resolved item appearing in **⚠️ Contradiction & Decision Log** as `HUMAN_RESOLVE`.

## Beat 4: Honest Benchmarks & Ablations (`2:10 – 2:50`)
1. Open **📊 30-Question Benchmark** (frozen v1 sanity gate: `30/30` vs Naive RAG `17/30`).
2. Open **📈 Evaluation** tab:
   - Point out **MemoryMesh v3.1** (**188/200 = 94.0% [89.8–96.5%]**) vs **Strong RAG Reader** (**123/200 = 61.5%**) vs **Strong RAG** (**106/200 = 53.0%**) vs **Naive RAG** (**101/200 = 50.5%**) across all 15 categories of the locked `benchmark_v3/test` split (200 unseen questions across 5 fresh worlds, including **39/40 = 97.5%** on the 520-message `stress_scale` world vs **45.0%** Strong RAG Reader).
   - Scroll to **Ablation Study (`benchmark_v3/dev`)** and **Public Subset (LongMemEval, 50 instances)**, highlighting both deterministic strengths on structured state tracking and honest offline limits (`92.0%` clean abstention vs `32.0%` Strong RAG Reader) when open-domain user chats run without live Gemini/Groq extraction.
