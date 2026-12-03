"""Tests covering Day 1-2 (schema, normalization, relations) and Day 3-4 (decision engine, retrieval, benchmark)."""

from __future__ import annotations

import json
from pathlib import Path

from memorymesh.config import QUESTIONS_PATH, SCENARIO_PATH
from memorymesh.decision_engine import compute_confidence
from memorymesh.evaluator import run_benchmark
from memorymesh.extractor import ClaimExtractor
from memorymesh.pipeline import MemoryMeshPipeline
from memorymesh.retriever import MemoryRetriever


def test_extractor_validates_and_caches(tmp_path: Path) -> None:
    cache_file = tmp_path / "cache.json"
    extractor = ClaimExtractor(cache_path=cache_file)
    claims, backend = extractor.extract(
        text="ServerA uses Python 3.12.",
        timestamp="2026-05-01T10:00:00",
        use_live_api=False,
    )
    assert backend == "offline_fallback"
    assert len(claims) == 1
    assert claims[0].subject == "ServerA"
    assert claims[0].attribute == "python_version"

    claims_cached, backend2 = extractor.extract(
        text="ServerA uses Python 3.12.",
        timestamp="2026-05-01T10:00:00",
        use_live_api=False,
    )
    assert backend2 == "cache"
    assert claims_cached[0].value == claims[0].value


def test_replace_coexist_modify_reject_disputed_and_dependency(tmp_path: Path) -> None:
    db = tmp_path / "test.db"
    cache = tmp_path / "cache.json"
    pipe = MemoryMeshPipeline(db_path=db, cache_path=cache, enable_nli=False, use_live_api=False)
    try:
        # 1. CREATE
        r1 = pipe.ingest_message("ServerA uses Python 3.10.", "official_doc", "2026-01-10T09:00:00", "m1")
        assert r1[0].decision == "CREATE"

        # 2. MODIFY (corroboration + alias normalization "Server-A")
        r2 = pipe.ingest_message("Server-A runs Python 3.10.", "runbook", "2026-01-12T09:00:00", "m2")
        assert r2[0].decision == "MODIFY"

        # 3. Dependent claim on ServerA:python_version
        pipe.extractor.cache["id:m_dep"] = [
            {
                "subject": "BillingAPI",
                "attribute": "task_queue",
                "value": "Celery 5.2",
                "time": "2026-02-01T09:00:00",
                "context": "global",
                "certainty": 0.9,
                "depends_on": ["ServerA:python_version"],
            }
        ]
        r_dep = pipe.ingest_message("BillingAPI uses Celery 5.2", "runbook", "2026-02-01T09:00:00", "m_dep")
        assert r_dep[0].decision == "CREATE"

        # 4. REPLACE + dependency flagging
        r3 = pipe.ingest_message("ServerA upgraded to Python 3.12.", "terraform_config", "2026-03-01T09:00:00", "m3")
        assert r3[0].decision == "REPLACE"
        assert len(r3[0].flagged_dependents) == 1
        dep_node = pipe.store.get_memory(r3[0].flagged_dependents[0])
        assert dep_node is not None and dep_node.needs_review is True

        # 5. REJECT low-reliability Slack rumor
        r4 = pipe.ingest_message("ServerA uses Python 3.9.", "slack_message", "2026-03-05T09:00:00", "m4")
        assert r4[0].decision == "REJECT"

        # 6. COEXIST prod vs staging
        r5 = pipe.ingest_message("ServerB uses Python 3.11 in prod.", "official_doc", "2026-02-01T09:00:00", "m5")
        r6 = pipe.ingest_message("ServerB uses Python 3.13 in staging.", "ci_cd_log", "2026-02-02T09:00:00", "m6")
        assert r5[0].decision == "CREATE"
        assert r6[0].decision == "COEXIST"

        # 7. DISPUTED (close time + similar reliability)
        r7 = pipe.ingest_message("Platform Team owns AuthService.", "engineering_email", "2026-04-02T10:00:00", "m7")
        r8 = pipe.ingest_message("Security Team owns AuthService.", "jira_ticket", "2026-04-02T16:00:00", "m8")
        assert r7[0].decision == "CREATE"
        assert r8[0].decision == "DISPUTED"

        # 8. As-Of time travel check
        ret = MemoryRetriever(pipe.store, pipe.normalizer)
        jan_hits = ret.retrieve("What Python does ServerA use?", as_of="2026-01-20T00:00:00", top_k=1)
        assert "3.10" in jan_hits[0].node.value
        mar_hits = ret.retrieve("What Python does ServerA use?", as_of="2026-03-10T00:00:00", top_k=1)
        assert "3.12" in mar_hits[0].node.value
    finally:
        pipe.close()


def test_confidence_formula() -> None:
    single = compute_confidence(0.90, "2026-03-01T00:00:00", "2026-03-01T00:00:00", 1)
    boosted = compute_confidence(0.90, "2026-03-01T00:00:00", "2026-03-01T00:00:00", 2)
    decayed = compute_confidence(0.90, "2026-01-01T00:00:00", "2026-06-01T00:00:00", 1)
    disputed = compute_confidence(0.90, "2026-03-01T00:00:00", "2026-03-01T00:00:00", 1, disputed=True)
    assert boosted > single
    assert decayed < single
    assert disputed < single


def test_full_scenario_benchmark(tmp_path: Path) -> None:
    messages = json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
    cache_copy = tmp_path / "cache.json"
    cache_copy.write_text(
        Path("data/extraction_cache.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    pipe = MemoryMeshPipeline(
        db_path=tmp_path / "bench.db",
        cache_path=cache_copy,
        enable_nli=False,
        use_live_api=False,
    )
    try:
        pipe.ingest_scenario(messages, reset=True)
        summary = run_benchmark(pipe, messages, QUESTIONS_PATH, save_path=None)
        assert summary["total"] == 30
        assert summary["memorymesh_correct"] >= 28
        assert summary["memorymesh_correct"] > summary["naive_rag_correct"]
    finally:
        pipe.close()
