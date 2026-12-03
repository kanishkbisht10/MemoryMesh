"""Phase 3 v3 tests: token-diff entity guard, hybrid_rerank vs vector on dev, legacy_v1 30/30, and 5k-node latency."""

from __future__ import annotations

import time
from pathlib import Path

from eval.harness import MemoryMeshSystem, evaluate_dataset
from eval.metrics import compute_latency_stats
from memorymesh.normalizer import EntityNormalizer
from memorymesh.schema import MemoryNode, MemoryStore
from memorymesh.service import MemoryService


def test_token_diff_guard_prevents_qualified_merges(tmp_path: Path) -> None:
    store = MemoryStore(tmp_path / "guard.db")
    try:
        for idx, name in enumerate(["ServerEast", "AuthAlpha", "GatewayPrime"]):
            store.add_memory(
                MemoryNode(
                    id=f"m_{idx}",
                    subject=name,
                    attribute="python_version",
                    value="Python 3.11",
                    context="global",
                    valid_from="2026-01-01T00:00:00",
                    valid_to=None,
                    source="official_doc",
                    source_reliability=0.95,
                    confidence=0.95,
                    status="current",
                    created_at="2026-01-01T00:00:00",
                )
            )
        norm = EntityNormalizer(store, entity_guard="token_diff")
        assert norm.normalize_subject("ServerWest") == "ServerWest"
        assert norm.normalize_subject("AuthBeta") == "AuthBeta"
        assert norm.normalize_subject("GatewaySpare") == "GatewaySpare"
        # Paraphrased filler variation still normalizes to existing entity
        assert norm.normalize_subject("the AuthAlpha service") == "AuthAlpha"
    finally:
        store.close()


def test_hybrid_rerank_preserves_legacy_v1_and_beats_or_matches_vector_on_dev(tmp_path: Path) -> None:
    mm_legacy = MemoryMeshSystem(enable_nli=True, use_live_api=False, retrieval_mode="hybrid_rerank")
    mm_vec = MemoryMeshSystem(enable_nli=False, use_live_api=False, retrieval_mode="vector", system_name="mm_vec")
    mm_hyb = MemoryMeshSystem(enable_nli=False, use_live_api=False, retrieval_mode="hybrid_rerank", system_name="mm_hyb")
    try:
        rep_leg = evaluate_dataset(mm_legacy, "legacy_v1", split="test", seed=42, reports_dir=tmp_path)
        assert rep_leg["metrics"]["qa_correct"] == 30

        rep_vec = evaluate_dataset(mm_vec, "benchmark_v2", split="dev", seed=42, reports_dir=tmp_path)
        rep_hyb = evaluate_dataset(mm_hyb, "benchmark_v2", split="dev", seed=42, reports_dir=tmp_path)
        assert rep_hyb["metrics"]["retrieval"]["hit@5"] >= rep_vec["metrics"]["retrieval"]["hit@5"]
        assert rep_hyb["metrics"]["qa_correct"] >= rep_vec["metrics"]["qa_correct"]
    finally:
        mm_legacy.close()
        mm_vec.close()
        mm_hyb.close()


def test_5000_node_persisted_retrieval_latency(tmp_path: Path) -> None:
    svc = MemoryService(
        db_path=tmp_path / "scale5k.db",
        cache_path=tmp_path / "cache.json",
        enable_nli=False,
        use_live_api=False,
        retrieval_mode="hybrid_rerank",
    )
    try:
        with svc.store._lock:
            cur = svc.store.conn.cursor()
            rows = []
            for i in range(5000):
                rows.append(
                    (
                        f"mem_{i}",
                        f"Service{i % 250}",
                        f"attr_{i % 20}",
                        f"val_{i}",
                        "prod" if i % 2 == 0 else "staging",
                        "2026-01-01T00:00:00",
                        None,
                        "official_doc",
                        0.95,
                        0.95,
                        "current" if i < 500 else "historical",
                        "[]",
                        '["official_doc"]',
                        0,
                        "",
                        "",
                        f"m_{i}",
                        "2026-01-01T00:00:00",
                        "[]",
                        "none",
                        None,
                    )
                )
            cur.executemany(
                "INSERT INTO memories VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                rows,
            )
            svc.store.conn.commit()
        svc.store.rebuild_graph()

        # First call warms persisted embeddings; subsequent 10 queries measure steady-state p95
        _ = svc.retrieve("What is Service10 attr_10 in prod?", top_k=5)
        lats = []
        for k in range(10):
            t0 = time.perf_counter()
            hits = svc.retrieve(f"What is Service{k} attr_{k} in prod?", top_k=5)
            lats.append((time.perf_counter() - t0) * 1000.0)
            assert len(hits) <= 5
        stats = compute_latency_stats(lats)
        assert stats["p95_ms"] < 2000.0
    finally:
        svc.close()
