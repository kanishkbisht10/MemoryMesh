"""Build precomputed MemoryMesh database and benchmark results (zero live API calls)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from memorymesh.config import CACHE_PATH, CONSTRAINTS_PATH, DB_PATH, EVAL_RESULTS_PATH, QUESTIONS_PATH, SCENARIO_PATH
from memorymesh.constraints import ConstraintEngine
from memorymesh.evaluator import run_benchmark
from memorymesh.pipeline import MemoryMeshPipeline


def main() -> None:
    messages = json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
    pipeline = MemoryMeshPipeline(
        db_path=DB_PATH,
        cache_path=CACHE_PATH,
        enable_nli=True,
        use_live_api=False,
    )
    try:
        pipeline.store.reset(preserve_constraints=False)
        if CONSTRAINTS_PATH.exists():
            ConstraintEngine(pipeline.store).load_rules_from_file(CONSTRAINTS_PATH)
        records = pipeline.ingest_scenario(messages, reset=True)
        summary = run_benchmark(
            pipeline=pipeline,
            messages=messages,
            questions_path=QUESTIONS_PATH,
            save_path=EVAL_RESULTS_PATH,
        )
        decisions: dict[str, int] = {}
        for r in records:
            decisions[r.decision] = decisions.get(r.decision, 0) + 1

        print(f"Ingested {len(messages)} messages -> {len(records)} decisions: {decisions}")
        print(
            f"Benchmark ({summary['total']} questions): "
            f"MemoryMesh = {summary['memorymesh_correct']}/{summary['total']} ({summary['memorymesh_accuracy']}%) vs "
            f"Naive RAG = {summary['naive_rag_correct']}/{summary['total']} ({summary['naive_rag_accuracy']}%)"
        )
        print("By category:")
        for cat, stats in summary["by_category"].items():
            print(
                f"  - {cat}: MemoryMesh {stats['memorymesh']}/{stats['total']} | "
                f"Naive RAG {stats['naive_rag']}/{stats['total']}"
            )
    finally:
        pipeline.close()


if __name__ == "__main__":
    main()
