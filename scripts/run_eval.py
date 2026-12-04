"""Single CLI entry point for all MemoryMesh v3 evaluations."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eval.harness import (
    MemoryMeshSystem,
    NaiveRAGSystem,
    REPORTS_DIR,
    evaluate_dataset,
    format_report_markdown,
)
from eval.datasets import __init__ as _ds_init  # noqa: F401
from memorymesh.baselines import (
    BM25System,
    HybridRAGSystem,
    NaiveRAGBaselineSystem,
    StrongRAGReaderSystem,
    StrongRAGSystem,
)
from memorymesh.config import CACHE_PATH


def build_system(name: str, cache_path: Path = CACHE_PATH):
    if name == "memorymesh":
        return MemoryMeshSystem(cache_path=cache_path, enable_nli=True, use_live_api=False)
    if name == "naive_rag":
        return NaiveRAGSystem()
    if name == "naive_rag_persisted":
        return NaiveRAGBaselineSystem()
    if name == "bm25":
        return BM25System()
    if name == "hybrid_rag":
        return HybridRAGSystem()
    if name == "strong_rag":
        return StrongRAGSystem()
    if name == "strong_rag_reader":
        return StrongRAGReaderSystem()
    raise ValueError(f"Unknown system '{name}'")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run MemoryMesh v3 evaluations")
    parser.add_argument("--dataset", required=True, help="Dataset folder under eval/datasets/")
    parser.add_argument("--split", default="dev", choices=["dev", "test"], help="Dataset split")
    parser.add_argument(
        "--system",
        default="memorymesh,naive_rag",
        help="Comma-separated system names",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--from-tuning",
        action="store_true",
        help="Mark run as part of tuning (blocked on locked test split)",
    )
    args = parser.parse_args()

    cache_override = Path(f"eval/datasets/{args.dataset}/extraction_cache.json")
    cache_path = cache_override if cache_override.exists() else CACHE_PATH

    reports = []
    for sys_name in [s.strip() for s in args.system.split(",") if s.strip()]:
        system = build_system(sys_name, cache_path=cache_path)
        try:
            rep = evaluate_dataset(
                system=system,
                dataset=args.dataset,
                split=args.split,
                seed=args.seed,
                from_tuning=args.from_tuning,
            )
            reports.append(rep)
        finally:
            system.close()

    md = format_report_markdown(reports)
    out_md = REPORTS_DIR / f"{args.dataset}_{args.split}_comparison.md"
    out_json = REPORTS_DIR / f"{args.dataset}_{args.split}_comparison.json"
    out_md.write_text(md, encoding="utf-8")
    out_json.write_text(json.dumps(reports, indent=2), encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
