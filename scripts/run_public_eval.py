"""Phase 7 runner: evaluate MemoryMesh, Strong RAG, and Naive RAG on the LongMemEval subset."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from eval.adapters.longmemeval import evaluate_longmemeval_subset
from eval.harness import MemoryMeshSystem, NaiveRAGSystem, REPORTS_DIR
from memorymesh.baselines import StrongRAGReaderSystem, StrongRAGSystem

DEFAULT_SAMPLE_PATH = (
    Path(__file__).resolve().parent.parent
    / "eval"
    / "datasets"
    / "public_subset"
    / "longmemeval_sample.json"
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate on public LongMemEval subset.")
    parser.add_argument("--path", default=str(DEFAULT_SAMPLE_PATH))
    parser.add_argument("--limit", type=int, default=50)
    args = parser.parse_args()

    systems = [MemoryMeshSystem(), StrongRAGReaderSystem(), StrongRAGSystem(), NaiveRAGSystem()]
    try:
        out = evaluate_longmemeval_subset(
            path=args.path,
            systems=systems,
            categories=("knowledge-update", "temporal-reasoning"),
            limit=args.limit,
            roles=("user",),
        )
    finally:
        for s in systems:
            s.close()

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    json_path = REPORTS_DIR / "longmemeval_public_subset.json"
    md_path = REPORTS_DIR / "longmemeval_public_subset.md"
    json_path.write_text(json.dumps(out, indent=2), encoding="utf-8")

    lines = [
        "# LongMemEval Public Subset Evaluation (Phase 7)",
        "",
        f"Seeded stratified sample (`seed=42`, `{out['instances']}` instances across `knowledge-update` & `temporal-reasoning`) from `xiaowu0162/longmemeval-cleaned/longmemeval_oracle.json`.",
        "Note: Evaluated offline without live LLM extraction — conversational user turns expose the exact domain boundary between MemoryMesh's offline technical extractor (which abstains cleanly rather than guessing) and full-text RAG. Provide `GEMINI_API_KEY` / `GROQ_API_KEY` in `.env` and run with live router caching to evaluate conversational LLM extraction.",
        "",
        "| System | Correct / Total | QA Accuracy | Abstention Rate | Median Latency (ms) |",
        "|---|---:|---:|---:|---:|",
    ]
    for r in out["reports"]:
        acc = round(r["qa_accuracy"] * 100.0, 1)
        abst = round(r["abstention_rate"] * 100.0, 1)
        lines.append(
            f"| {r['system']} | {r['qa_correct']}/{r['total_questions']} | {acc:.1f}% | {abst:.1f}% | {r['latency']['median_ms']:.2f} |"
        )
    lines.append("")
    md_text = "\n".join(lines)
    md_path.write_text(md_text, encoding="utf-8")
    print(md_text)


if __name__ == "__main__":
    main()
