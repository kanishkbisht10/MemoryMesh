"""Phase 1 v3 tests: benchmark_v2 validation and baseline MemoryMesh dev run (< 100%)."""

from __future__ import annotations

from eval.harness import MemoryMeshSystem, evaluate_dataset
from scripts.validate_benchmark import validate_benchmark_v2


def test_benchmark_v2_validates_and_hashes_match() -> None:
    stats = validate_benchmark_v2()
    assert stats["messages"] == 168
    assert stats["questions"] == 140
    assert stats["categories"] == 14


def test_current_memorymesh_scores_below_100_on_dev(tmp_path) -> None:
    mm = MemoryMeshSystem(enable_nli=False, use_live_api=False)
    try:
        rep = evaluate_dataset(mm, "benchmark_v2", split="dev", seed=42, reports_dir=tmp_path)
        assert rep["metrics"]["total_questions"] == 70
        assert rep["metrics"]["qa_correct"] < 70
    finally:
        mm.close()
