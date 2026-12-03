"""Phase 7 verification tests: public LongMemEval adapter and offline subset runner."""

from __future__ import annotations

from pathlib import Path

from eval.adapters.longmemeval import (
    convert_longmemeval_instance,
    evaluate_longmemeval_subset,
    load_longmemeval_instances,
    parse_longmemeval_date,
)
from eval.harness import MemoryMeshSystem, NaiveRAGSystem
from memorymesh.baselines import StrongRAGSystem

SAMPLE_PATH = Path("eval/datasets/public_subset/longmemeval_sample.json")


def test_longmemeval_date_and_schema_conversion():
    assert parse_longmemeval_date("2023/04/11 (Tue) 04:23") == "2023-04-11T04:23:00"
    assert SAMPLE_PATH.exists()
    instances = load_longmemeval_instances(SAMPLE_PATH, limit=4)
    assert len(instances) == 4
    for inst in instances:
        assert inst["messages"], "Converted episode must contain user turns"
        assert inst["question"]["category"] in {"knowledge-update", "temporal-reasoning"}
        assert "T" in inst["messages"][0]["timestamp"]


def test_longmemeval_adapter_runs_memorymesh_and_baselines():
    systems = [MemoryMeshSystem(), StrongRAGSystem(), NaiveRAGSystem()]
    try:
        out = evaluate_longmemeval_subset(SAMPLE_PATH, systems, limit=2)
        assert out["instances"] == 2
        assert len(out["reports"]) == 3
        for rep in out["reports"]:
            assert rep["total_questions"] == 2
            assert 0.0 <= rep["qa_accuracy"] <= 1.0
    finally:
        for s in systems:
            s.close()
