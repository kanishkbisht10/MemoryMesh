"""MemoryMesh v3.1 verification tests: LLM router, rate limits, JSON repair, borderline merges, metrics, and benchmark_v3."""

from __future__ import annotations

from pathlib import Path

from eval.metrics import check_qa_match, contains_term, llm_judge_answer, wilson_ci_95
from memorymesh.baselines import StrongRAGReaderSystem
from memorymesh.llm_router import FreeLLMRouter, ProviderRateLimiter, RateLimitExhausted
from memorymesh.normalizer import EntityNormalizer
from memorymesh.schema import MemoryStore
from scripts.validate_benchmark import validate_benchmark_v3


def test_contains_term_period_vs_semver_and_wilson_ci():
    # Sentence punctuation period must match cleanly for raw RAG chunks
    assert contains_term("OrderQueue port updated to 5671.", "5671")
    assert contains_term("CatalogDB upgraded to PostgreSQL 16.", "PostgreSQL 16")
    assert contains_term("EdgeProxy upgraded to Python 3.11.", "Python 3.11")
    # Sub-version safety preserved
    assert not contains_term("EdgeProxy upgraded to Python 3.12.", "Python 3.1")
    assert not contains_term("Server running 3.11.4", "3.11")

    ok, _, _ = check_qa_match("OrderQueue port updated to 5671.", ["5671"], ["5672"])
    assert ok

    lo, hi = wilson_ci_95(184, 200)
    assert 0.87 <= lo <= 0.90 and 0.94 <= hi <= 0.96


def test_free_llm_router_failover_repair_batch_cache(tmp_path: Path):
    calls: list[tuple[str, str]] = []

    def fake_transport(provider: str, model: str, prompt: str) -> str:
        calls.append((provider, model))
        if provider == "gemini" and "FAIL_GEMINI" in prompt:
            raise RuntimeError("429 Too Many Requests")
        if "MALFORMED_ONCE" in prompt and "Malformed output:" not in prompt:
            return "not json at all"
        if "Malformed output:" in prompt:
            return '{"subject": "Alpha", "attribute": "port", "value": "8080"}'
        if "Batch" in prompt or "Messages:" in prompt:
            return '{"m1": [{"subject": "Alpha", "attribute": "port", "value": "8080", "time": "2026-01-01T00:00:00", "context": "global", "certainty": 0.9, "depends_on": []}], "m2": []}'
        if "Entity A:" in prompt:
            return '{"same_entity": true, "reason": "abbreviated"}'
        return '{"ok": true}'

    sleeps: list[float] = []
    router = FreeLLMRouter(
        cache_path=tmp_path / "router_cache.json",
        max_retries=2,
        retry_base_sec=0.1,
        sleep_fn=sleeps.append,
        transport_fn=fake_transport,
    )

    # 1. Failover Gemini -> Groq + cache persistence
    res1 = router.complete_json("FAIL_GEMINI return json", task="t1")
    assert res1["ok"] is True
    assert res1["provider"] == "groq"
    assert res1["data"] == {"ok": True}
    assert len(sleeps) == 1  # exponential backoff once before switching provider

    # Resumed from cache on repeat (0 transport calls)
    n_before = len(calls)
    res1_cached = router.complete_json("FAIL_GEMINI return json", task="t1")
    assert res1_cached["cached"] is True
    assert len(calls) == n_before

    # 2. Malformed JSON auto repair retry
    res2 = router.complete_json("MALFORMED_ONCE please", task="t2")
    assert res2["ok"] is True
    assert res2["data"]["value"] == "8080"

    # 3. Cross-provider exclusion (judging excludes extraction provider)
    res_judge = router.complete_json("Judge this", task="judge", excluded_providers=("gemini",))
    assert res_judge["ok"] is True
    assert res_judge["provider"] == "groq"

    # 4. Batch extraction + resume
    msgs = [
        {"id": "m1", "timestamp": "2026-01-01T00:00:00", "text": "Alpha port is 8080."},
        {"id": "m2", "timestamp": "2026-01-02T00:00:00", "text": "Coffee run at 3pm?"},
    ]
    batch_res = router.extract_claims_batch(msgs, batch_size=8)
    assert len(batch_res["m1"]["claims"]) == 1
    assert batch_res["m2"]["claims"] == []
    n_calls_after_batch = len(calls)
    batch_res2 = router.extract_claims_batch(msgs, batch_size=8)
    assert len(calls) == n_calls_after_batch and len(batch_res2) == 2


def test_rate_limiter_daily_cap():
    t = 0.0
    lim = ProviderRateLimiter(rpm=2, rpd=2, clock=lambda: t)
    lim.acquire(sleep_fn=lambda _: None)
    lim.acquire(sleep_fn=lambda _: None)
    try:
        lim.acquire(sleep_fn=lambda _: None)
        assert False, "Expected RateLimitExhausted"
    except RateLimitExhausted:
        pass


def test_borderline_entity_llm_adjudication_and_token_guard(tmp_path: Path):
    def fake_transport(provider: str, model: str, prompt: str) -> str:
        return '{"same_entity": true, "reason": "alias match"}'

    router = FreeLLMRouter(cache_path=tmp_path / "ent_cache.json", transport_fn=fake_transport)
    store = MemoryStore(tmp_path / "norm.db")
    try:
        from memorymesh.schema import MemoryNode

        store.add_memory(
            MemoryNode(
                id="n1",
                subject="ServerEast",
                attribute="port",
                value="8080",
                context="global",
                valid_from="2026-01-01T00:00:00",
                valid_to=None,
                source="official_doc",
                source_reliability=0.95,
                confidence=0.95,
                status="current",
            )
        )
        norm = EntityNormalizer(store, llm_router=router, enable_llm_adjudication=True)
        # token_diff guard blocks ServerWest BEFORE LLM adjudication can ever merge it
        assert norm.normalize_subject("ServerWest") == "ServerWest"
    finally:
        store.close()


def test_strong_rag_reader_and_benchmark_v3_integrity(tmp_path: Path):
    stats = validate_benchmark_v3()
    assert stats["questions"] >= 400
    assert stats["dev_worlds"] >= 4 and stats["test_worlds"] >= 5

    reader = StrongRAGReaderSystem(db_path=tmp_path / "sr.db", use_live_api=False)
    try:
        reader.ingest(
            [
                {"id": "1", "timestamp": "2026-01-10T10:00:00", "source": "official_doc", "text": "AtlasProxy runs Python 3.10."},
                {"id": "2", "timestamp": "2026-03-10T10:00:00", "source": "official_doc", "text": "AtlasProxy upgraded to Python 3.12."},
            ]
        )
        ans_now = reader.answer({"question": "What Python does AtlasProxy run?"})
        assert "3.12" in ans_now["answer_text"]
        ans_jan = reader.answer({"question": "What Python did AtlasProxy run in January?", "as_of": "2026-01-20T10:00:00"})
        assert "3.10" in ans_jan["answer_text"]
    finally:
        reader.close()
