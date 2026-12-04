"""v3.1 Final: Run the single locked benchmark_v3/test evaluation once across MemoryMesh and all fair baselines."""

from __future__ import annotations

import argparse
import json

from eval.harness import (
    MemoryMeshSystem,
    NaiveRAGSystem,
    REPORTS_DIR,
    evaluate_dataset,
    format_report_markdown,
)
from memorymesh.baselines import BM25System, HybridRAGSystem, StrongRAGReaderSystem, StrongRAGSystem


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="benchmark_v3")
    args = parser.parse_args()
    ds = args.dataset

    systems = [
        MemoryMeshSystem(),
        StrongRAGReaderSystem(),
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
                dataset=ds,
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
    comp_json = REPORTS_DIR / f"{ds}_test_comparison.json"
    comp_md = REPORTS_DIR / f"{ds}_test_comparison.md"
    comp_json.write_text(json.dumps(reports, indent=2), encoding="utf-8")
    md_text = format_report_markdown(reports)
    comp_md.write_text(md_text, encoding="utf-8")
    print(md_text)


if __name__ == "__main__":
    main()
