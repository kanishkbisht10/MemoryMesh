"""Phase 8: Run the locked benchmark_v2/test evaluation once across MemoryMesh and all baselines."""

from __future__ import annotations

import json

from eval.harness import MemoryMeshSystem, NaiveRAGSystem, REPORTS_DIR, evaluate_dataset, format_report_markdown
from memorymesh.baselines import BM25System, HybridRAGSystem, StrongRAGSystem


def main() -> None:
    systems = [
        MemoryMeshSystem(),
        StrongRAGSystem(),
        HybridRAGSystem(),
        NaiveRAGSystem(),
        BM25System(),
    ]
    reports = []
    try:
        for sys in systems:
            rep = evaluate_dataset(
                system=sys,
                dataset="benchmark_v2",
                split="test",
                seed=42,
                from_tuning=False,
                save_report=True,
            )
            reports.append(rep)
    finally:
        for s in systems:
            s.close()

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    comp_json = REPORTS_DIR / "benchmark_v2_test_comparison.json"
    comp_md = REPORTS_DIR / "benchmark_v2_test_comparison.md"
    comp_json.write_text(json.dumps(reports, indent=2), encoding="utf-8")
    md_text = format_report_markdown(reports)
    comp_md.write_text(md_text, encoding="utf-8")
    print(md_text)


if __name__ == "__main__":
    main()
