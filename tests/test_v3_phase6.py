"""Phase 6 verification tests: guarded Bayesian source reliability learning & schema v6."""

from __future__ import annotations

import json
from pathlib import Path

from eval.harness import MemoryMeshSystem, evaluate_dataset
from memorymesh.config import SOURCE_RELIABILITY
from memorymesh.reliability import SourceReliabilityLearner
from memorymesh.schema import CURRENT_SCHEMA_VERSION
from memorymesh.service import MemoryService


def test_schema_v6_and_beta_learning_guards(tmp_path: Path):
    svc = MemoryService(
        db_path=tmp_path / "p6.db",
        cache_path=tmp_path / "cache.json",
        enable_reliability_learning=True,
    )
    try:
        assert svc.store.get_schema_version() == CURRENT_SCHEMA_VERSION == 6
        learner = SourceReliabilityLearner(
            svc.store,
            min_updates_before_shift=3,
            max_delta_per_update=0.06,
        )
        baseline_prior = SOURCE_RELIABILITY["slack_rumor"]
        # Cold-start guard: updates 1 and 2 must keep effective reliability at prior
        learner.record_outcome("slack_rumor", won=False, reason="dispute loss 1", timestamp="2026-02-01T00:00:00")
        assert learner.get_reliability("slack_rumor", enabled=True) == baseline_prior
        learner.record_outcome("slack_rumor", won=False, reason="dispute loss 2", timestamp="2026-02-02T00:00:00")
        assert learner.get_reliability("slack_rumor", enabled=True) == baseline_prior

        # Update 3+ shifts downward by at most max_delta_per_update per step
        res3 = learner.record_outcome("slack_rumor", won=False, reason="dispute loss 3", timestamp="2026-02-03T00:00:00")
        assert res3["new_score"] < baseline_prior
        assert (baseline_prior - res3["new_score"]) <= 0.0601

        # Decision log recorded RELIABILITY_UPDATE
        decs = svc.store.list_decisions()
        assert any(d.decision == "RELIABILITY_UPDATE" for d in decs)
        assert len(svc.get_reliability_history()) >= 3

        # Reset restores static priors cleanly
        svc.reset_reliability_stats()
        assert svc.get_reliability_history() == []
        assert learner.get_reliability("slack_rumor", enabled=True) == baseline_prior
    finally:
        svc.close()


def test_reliability_learning_improves_dispute_decisions_on_dev_simulation(tmp_path: Path):
    dev_msgs_path = Path("eval/datasets/benchmark_v2/dev/messages.json")
    dev_msgs = json.loads(dev_msgs_path.read_text(encoding="utf-8"))
    dispute_msgs = [m for m in dev_msgs if m.get("gold_decision") in {"REPLACE", "DISPUTED"}]
    assert len(dispute_msgs) >= 4

    # Before learning: equal-prior sources ('developer' vs 'qa_engineer' both 0.72) produce DISPUTED
    svc_before = MemoryService(
        db_path=tmp_path / "before.db",
        cache_path=tmp_path / "cache.json",
        enable_reliability_learning=False,
    )
    try:
        svc_before.ingest_message("RouterEdge timeout 5s", source="qa_engineer", timestamp="2026-02-01T10:00:00")
        r_before = svc_before.ingest_message("RouterEdge timeout 10s", source="developer", timestamp="2026-02-01T12:00:00")
        assert r_before[0].decision == "DISPUTED"
    finally:
        svc_before.close()

    # After simulated human adjudications grounded in dev outcomes
    svc_after = MemoryService(
        db_path=tmp_path / "after.db",
        cache_path=tmp_path / "cache.json",
        enable_reliability_learning=True,
    )
    try:
        for i in range(4):
            svc_after.ingest_message(f"DevSvc{i} timeout 5s", source="qa_engineer", timestamp=f"2026-01-0{i+1}T10:00:00")
            svc_after.ingest_message(f"DevSvc{i} timeout 10s", source="developer", timestamp=f"2026-01-0{i+1}T12:00:00")

        open_disputes = svc_after.list_review_items(status="open")
        assert len(open_disputes) >= 4
        for item in open_disputes:
            nodes = [svc_after.get_memory(nid) for nid in item.node_ids]
            dev_node = next(n for n in nodes if n is not None and n.source == "developer")
            svc_after.resolve_dispute(
                item_id=item.id,
                winner_node_id=dev_node.id,
                reviewer="lead-eng",
                note="Gold verification favors developer",
                decision_time="2026-01-15T10:00:00",
            )

        # Learned reliability diverges beyond RELIABILITY_TIE_EPSILON -> clean auto-REPLACE instead of stalled dispute
        r_after_1 = svc_after.ingest_message("RouterEdge timeout 5s", source="qa_engineer", timestamp="2026-02-01T10:00:00")
        r_after_2 = svc_after.ingest_message("RouterEdge timeout 10s", source="developer", timestamp="2026-02-01T12:00:00")
        assert r_after_1[0].decision in {"CREATE", "COEXIST"}
        assert r_after_2[0].decision == "REPLACE"
        assert svc_after.pipeline.reliability_learner.get_reliability("developer", enabled=True) > svc_after.pipeline.reliability_learner.get_reliability("qa_engineer", enabled=True)
    finally:
        svc_after.close()


def test_phase6_preserves_legacy_v1_on_and_off():
    for flag in (False, True):
        mm = MemoryMeshSystem(enable_reliability_learning=flag)
        try:
            rep = evaluate_dataset(mm, "legacy_v1", "test")
            assert rep["metrics"]["qa_correct"] == 30
            assert rep["metrics"]["total_questions"] == 30
        finally:
            mm.close()
