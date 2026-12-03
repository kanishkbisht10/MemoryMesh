"""Phase 5 verification tests: answer synthesis with uncertainty, citations, and hallucination guard."""

from __future__ import annotations

from pathlib import Path

from eval.harness import MemoryMeshSystem, evaluate_dataset
from eval.metrics import llm_judge_answer
from memorymesh.answering import verify_grounded_output
from memorymesh.schema import MemoryNode
from memorymesh.service import MemoryService


def test_grounded_answer_citations_disputed_and_unknown(tmp_path: Path):
    svc = MemoryService(db_path=tmp_path / "p5.db", cache_path=tmp_path / "cache.json")

    # Known settled fact
    svc.ingest_message(
        text="ServerAlpha runs Python 3.12 in prod infrastructure.",
        source="official_docs",
        timestamp="2026-01-10T10:00:00",
    )
    ans_known = svc.answer_question("What Python version does ServerAlpha run in prod?")
    assert ans_known.status == "current"
    assert "3.12" in ans_known.answer_text
    assert len(ans_known.sources) >= 1
    assert len(ans_known.citations) >= 1

    # Equal-reliability contradiction -> disputed, cites both sides
    svc.ingest_message(
        text="CacheBeta eviction policy is LRU in global cache.",
        source="developer",
        timestamp="2026-02-01T10:00:00",
    )
    svc.ingest_message(
        text="CacheBeta eviction policy is LFU in global cache.",
        source="developer",
        timestamp="2026-02-02T10:00:00",
    )
    ans_disp = svc.answer_question("What is CacheBeta eviction policy right now?")
    assert ans_disp.status == "disputed"
    assert ans_disp.needs_review is True
    assert "LRU" in ans_disp.answer_text and "LFU" in ans_disp.answer_text
    assert len(ans_disp.citations) >= 2
    assert len(ans_disp.sources) >= 1

    # Completely unknown subject -> must abstain cleanly
    ans_unknown = svc.answer_question("What port does QuantumProxy use right now?")
    assert ans_unknown.status == "unknown"
    assert len(ans_unknown.sources) == 0
    svc.close()


def test_verify_grounded_output_rejects_hallucinations():
    fact = MemoryNode(
        id="n1",
        subject="ServerAlpha",
        attribute="python_version",
        value="3.12",
        context="prod",
        valid_from="2026-01-10T10:00:00",
        valid_to=None,
        source="official_docs",
        source_reliability=0.95,
        confidence=0.95,
        status="current",
    )
    assert verify_grounded_output(
        "ServerAlpha python_version is 3.12 (prod, source: official_docs).",
        [fact],
        "What Python version does ServerAlpha use?",
    )
    # Hallucinated version number
    assert not verify_grounded_output(
        "ServerAlpha python_version is 3.14.",
        [fact],
        "What Python version does ServerAlpha use?",
    )
    # Hallucinated entity name
    assert not verify_grounded_output(
        "BackupGateway uses 3.12.",
        [fact],
        "What Python version does ServerAlpha use?",
    )


def test_llm_judge_fallback_and_cache(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("MEMORYMESH_OLLAMA_MODEL", raising=False)
    cache_file = tmp_path / "judge_cache.json"
    res1 = llm_judge_answer(
        "What port?",
        "Gateway port is 8443",
        ["8443"],
        gold_type="value",
        cache_path=cache_file,
    )
    assert res1["verdict"] is True
    assert res1["cached"] is False
    res2 = llm_judge_answer(
        "What port?",
        "Gateway port is 8443",
        ["8443"],
        gold_type="value",
        cache_path=cache_file,
    )
    assert res2["verdict"] is True
    assert res2["cached"] is True


def test_phase5_preserves_legacy_v1_score():
    mm = MemoryMeshSystem(enable_answer_synthesis=True)
    try:
        report = evaluate_dataset(mm, "legacy_v1", "test")
        assert report["metrics"]["qa_correct"] == 30
        assert report["metrics"]["total_questions"] == 30
    finally:
        mm.close()
