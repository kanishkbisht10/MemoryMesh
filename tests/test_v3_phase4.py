"""Phase 4 v3 tests: canonicalizer, multi-claim extraction, policies, consensus, and dev accuracy gain."""

from __future__ import annotations

from pathlib import Path

from eval.harness import MemoryMeshSystem, evaluate_dataset
from memorymesh.canonicalizer import canonicalize_value
from memorymesh.policies import get_attribute_policy
from memorymesh.service import MemoryService


def test_canonicalizer_equivalences() -> None:
    assert canonicalize_value("15 minutes") == canonicalize_value("900 seconds")
    assert canonicalize_value("30 days") == canonicalize_value("1 month")
    assert canonicalize_value("Python v3.12.0") == canonicalize_value("Python 3.12")
    assert canonicalize_value("enabled") == canonicalize_value("true")


def test_15_minutes_vs_900_seconds_treated_as_same(tmp_path: Path) -> None:
    svc = MemoryService(
        db_path=tmp_path / "canon.db",
        cache_path=tmp_path / "cache.json",
        enable_nli=False,
        use_live_api=False,
    )
    try:
        r1 = svc.ingest_message("TokenIssuer token TTL is 15 minutes in prod.", "official_doc", "2026-03-01T10:00:00", "m1")
        r2 = svc.ingest_message("TokenIssuer token TTL is 900 seconds in prod.", "runbook", "2026-03-10T10:00:00", "m2")
        assert r1[0].decision == "CREATE"
        assert r2[0].decision == "MODIFY"
        assert r2[0].relation == "same"
    finally:
        svc.close()


def test_per_attribute_policies_and_multi_claim(tmp_path: Path) -> None:
    fast = get_attribute_policy("rate_limit", use_per_attribute=True)
    stable = get_attribute_policy("database_engine", use_per_attribute=True)
    assert fast.decay_half_life_days < stable.decay_half_life_days

    svc = MemoryService(
        db_path=tmp_path / "multi.db",
        cache_path=tmp_path / "cache.json",
        enable_nli=False,
        use_live_api=False,
        enable_multi_claim=True,
    )
    try:
        recs = svc.ingest_message(
            "ServerWest runs on Ubuntu 24.04 and exposes metrics on port 9100.",
            "official_doc",
            "2026-03-18T10:00:00",
            "mc1",
        )
        assert len(recs) == 2
        vals = {m.attribute: m.value for m in svc.list_memories()}
        assert vals["base_os"] == "Ubuntu 24.04"
        assert vals["metrics_port"] == "9100"
    finally:
        svc.close()


def test_phase4_improves_dev_and_keeps_legacy_v1_30_of_30(tmp_path: Path) -> None:
    mm_leg = MemoryMeshSystem(enable_nli=True, use_live_api=False)
    mm_off = MemoryMeshSystem(
        enable_nli=False,
        use_live_api=False,
        enable_multi_claim=False,
        enable_canonicalizer=False,
        system_name="mm_no_p4",
    )
    mm_on = MemoryMeshSystem(enable_nli=False, use_live_api=False)
    try:
        rep_leg = evaluate_dataset(mm_leg, "legacy_v1", split="test", seed=42, reports_dir=tmp_path)
        assert rep_leg["metrics"]["qa_correct"] == 30

        rep_off = evaluate_dataset(mm_off, "benchmark_v2", split="dev", seed=42, reports_dir=tmp_path)
        rep_on = evaluate_dataset(mm_on, "benchmark_v2", split="dev", seed=42, reports_dir=tmp_path)

        assert rep_on["metrics"]["extraction"]["f1"] > rep_off["metrics"]["extraction"]["f1"]
        assert rep_on["metrics"]["qa_correct"] > rep_off["metrics"]["qa_correct"]
    finally:
        mm_leg.close()
        mm_off.close()
        mm_on.close()
