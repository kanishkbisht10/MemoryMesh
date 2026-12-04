"""Phase 8: Run single-flag ablations on benchmark_v2/dev and save summary reports."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from eval.harness import MemoryMeshSystem, REPORTS_DIR, evaluate_dataset

CONFIGS: list[tuple[str, dict[str, Any]]] = [
    ("Full v3 (all flags default)", {}),
    ("No Cross-Encoder Reranker (hybrid)", {"retrieval_mode": "hybrid"}),
    ("Vector Only (no BM25 / no reranker)", {"retrieval_mode": "vector"}),
    ("BM25 Only", {"retrieval_mode": "bm25"}),
    ("Legacy Suffix Entity Guard", {"entity_guard": "suffix"}),
    ("No Value Canonicalizer", {"enable_canonicalizer": False}),
    ("No Per-Attribute Policies", {"enable_per_attribute_policy": False}),
    ("No Multi-Source Consensus", {"enable_consensus": False}),
    ("No Multi-Claim Splitting", {"enable_multi_claim": False}),
    ("No Answer Synthesis", {"enable_answer_synthesis": False}),
    ("With Reliability Learning On (cold-start guarded)", {"enable_reliability_learning": True}),
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="benchmark_v3")
    args = parser.parse_args()
    ds = args.dataset

    results: list[dict[str, Any]] = []
    for label, kwargs in CONFIGS:
        sys = MemoryMeshSystem(system_name=label, **kwargs)
        try:
            rep = evaluate_dataset(
                system=sys,
                dataset=ds,
                split="dev",
                seed=42,
                from_tuning=True,
                save_report=False,
            )
            m = rep["metrics"]
            results.append(
                {
                    "variant": label,
                    "flags": kwargs,
                    "qa_correct": m["qa_correct"],
                    "total_questions": m["total_questions"],
                    "qa_accuracy": m["qa_accuracy"],
                    "abstention_accuracy": m.get("abstention_accuracy"),
                    "staleness_error": m["staleness_error"],
                    "hit_at_5": m["retrieval"]["hit@5"],
                    "mrr": m["retrieval"]["mrr"],
                    "extraction_f1": (m.get("extraction") or {}).get("f1", 0.0),
                    "decision_accuracy": (m.get("decision") or {}).get("accuracy", 0.0),
                    "median_ms": m["latency"]["median_ms"],
                }
            )
        finally:
            sys.close()

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    json_path = REPORTS_DIR / f"ablations_{ds}_dev.json"
    md_path = REPORTS_DIR / f"ablations_{ds}_dev.md"
    json_path.write_text(json.dumps(results, indent=2), encoding="utf-8")

    base_acc = results[0]["qa_accuracy"] if results else 0.0
    lines = [
        f"# MemoryMesh v3.1 Ablation Study (`{ds}/dev`)",
        "",
        "| Variant | QA Correct | QA Acc | Delta vs Full | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        acc_pct = r["qa_accuracy"] * 100.0
        delta_pct = (r["qa_accuracy"] - base_acc) * 100.0
        abst = f"{r['abstention_accuracy'] * 100.0:.1f}%" if r["abstention_accuracy"] is not None else "n/a"
        lines.append(
            f"| {r['variant']} | {r['qa_correct']}/{r['total_questions']} | {acc_pct:.1f}% | "
            f"{delta_pct:+.1f}% | {abst} | {r['staleness_error'] * 100.0:.1f}% | "
            f"{r['hit_at_5'] * 100.0:.1f}% | {r['mrr']:.3f} | {r['extraction_f1']:.3f} | "
            f"{r['decision_accuracy'] * 100.0:.1f}% | {r['median_ms']:.2f} |"
        )
    lines.append("")
    md_text = "\n".join(lines)
    md_path.write_text(md_text, encoding="utf-8")
    print(md_text)


if __name__ == "__main__":
    main()
