"""Phase 0 v3 tests: metrics unit tests, split guard, and legacy_v1 exact reproduction."""

from __future__ import annotations

import pytest

from eval.harness import MemoryMeshSystem, NaiveRAGSystem, evaluate_dataset
from eval.metrics import compute_all_metrics, compute_extraction_f1


def test_metrics_on_tiny_examples() -> None:
    ext = compute_extraction_f1(
        predicted_claims_per_msg=[
            [{"subject": "ServerA", "attribute": "python_version", "value": "Python 3.12", "context": "global"}],
            [{"subject": "ServerB", "attribute": "owner", "value": "Wrong", "context": "global"}],
        ],
        gold_claims_per_msg=[
            [{"subject": "ServerA", "attribute": "python_version", "value": "Python 3.12", "context": "global"}],
            [{"subject": "ServerB", "attribute": "owner", "value": "Infra", "context": "global"}],
        ],
    )
    assert ext["tp"] == 1 and ext["fp"] == 1 and ext["fn"] == 1
    assert ext["f1"] == 0.5

    rows = [
        {"id": "1", "category": "update", "question": "Q1", "gold_type": "value", "correct": True, "abstention_correct": True, "stale": False, "latency_ms": 5.0},
        {"id": "2", "category": "update", "question": "Q2", "gold_type": "value", "correct": False, "abstention_correct": False, "stale": True, "latency_ms": 15.0},
        {"id": "3", "category": "abstain", "question": "Q3", "gold_type": "unknown", "correct": True, "abstention_correct": True, "stale": False, "latency_ms": 10.0},
    ]
    qs = [
        {"id": "1", "category": "update", "gold_type": "value", "expected_keywords": ["3.12"], "forbidden_keywords": ["3.10"]},
        {"id": "2", "category": "update", "gold_type": "value", "expected_keywords": ["3.12"], "forbidden_keywords": ["3.10"]},
        {"id": "3", "category": "abstain", "gold_type": "unknown", "expected_keywords": []},
    ]
    rets = [
        [{"text": "ServerA python_version: 3.12"}],
        [{"text": "ServerA python_version: 3.10"}, {"text": "ServerA python_version: 3.12"}],
        [],
    ]
    m = compute_all_metrics(
        question_rows=rows,
        retrieved_lists=rets,
        questions=qs,
        latencies_ms=[5.0, 15.0, 10.0],
        predicted_decisions=["CREATE", "REPLACE"],
        gold_decisions=["CREATE", "REJECT"],
    )
    assert m["qa_correct"] == 2
    assert m["abstention_accuracy"] == 1.0
    assert m["staleness_error"] == round(1 / 3, 4)
    assert m["retrieval"]["hit@1"] == 0.5
    assert m["retrieval"]["hit@3"] == 1.0
    assert m["retrieval"]["mrr"] == 0.75
    assert m["decision"]["accuracy"] == 0.5
    assert m["latency"]["median_ms"] == 10.0


def test_split_guard_blocks_tuning_on_locked_test(tmp_path) -> None:
    mm = MemoryMeshSystem(enable_nli=False, use_live_api=False)
    try:
        with pytest.raises(PermissionError, match="Split guard"):
            evaluate_dataset(
                system=mm,
                dataset="legacy_v1",
                split="test",
                from_tuning=True,
                save_report=False,
            )
    finally:
        mm.close()


def test_legacy_v1_exact_reproducibility(tmp_path) -> None:
    mm = MemoryMeshSystem(enable_nli=True, use_live_api=False)
    rag = NaiveRAGSystem()
    try:
        rep_mm_1 = evaluate_dataset(mm, "legacy_v1", split="test", seed=42, reports_dir=tmp_path)
        rep_mm_2 = evaluate_dataset(mm, "legacy_v1", split="test", seed=42, reports_dir=tmp_path)
        rep_rag = evaluate_dataset(rag, "legacy_v1", split="test", seed=42, reports_dir=tmp_path)

        assert rep_mm_1["metrics"]["qa_correct"] == 30
        assert rep_mm_2["metrics"]["qa_correct"] == 30
        # v3.1 sentence-period fix in eval/metrics.py uncovers 1 valid raw-chunk match (17 -> 18) for NaiveRAG.
        assert rep_rag["metrics"]["qa_correct"] == 18
        strip_lat = lambda rows: [{k: v for k, v in r.items() if k != "latency_ms"} for r in rows]
        assert strip_lat(rep_mm_1["details"]) == strip_lat(rep_mm_2["details"])
    finally:
        mm.close()
        rag.close()
