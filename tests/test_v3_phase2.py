"""Phase 2 v3 tests: baseline ladder (BM25, Hybrid, Strong RAG) and Strong RAG > Naive RAG on dev."""

from __future__ import annotations

from eval.harness import NaiveRAGSystem, evaluate_dataset
from memorymesh.baselines import BM25System, HybridRAGSystem, StrongRAGSystem


def test_baseline_ladder_on_benchmark_v2_dev(tmp_path) -> None:
    naive = NaiveRAGSystem()
    bm25 = BM25System()
    hybrid = HybridRAGSystem(db_path=tmp_path / "hybrid.db")
    strong = StrongRAGSystem(db_path=tmp_path / "strong.db")
    try:
        rep_naive = evaluate_dataset(naive, "benchmark_v2", split="dev", seed=42, reports_dir=tmp_path)
        rep_bm25 = evaluate_dataset(bm25, "benchmark_v2", split="dev", seed=42, reports_dir=tmp_path)
        rep_hybrid = evaluate_dataset(hybrid, "benchmark_v2", split="dev", seed=42, reports_dir=tmp_path)
        rep_strong = evaluate_dataset(strong, "benchmark_v2", split="dev", seed=42, reports_dir=tmp_path)

        assert rep_bm25["metrics"]["total_questions"] == 70
        assert rep_hybrid["metrics"]["retrieval"]["hit@5"] >= rep_bm25["metrics"]["retrieval"]["hit@5"]
        assert rep_strong["metrics"]["retrieval"]["hit@5"] >= rep_naive["metrics"]["retrieval"]["hit@5"]
        assert rep_strong["metrics"]["retrieval"]["mrr"] > rep_naive["metrics"]["retrieval"]["mrr"]
        # Acceptance criterion: Strong RAG must beat Naive RAG on dev
        assert rep_strong["metrics"]["qa_correct"] > rep_naive["metrics"]["qa_correct"]
    finally:
        naive.close()
        bm25.close()
        hybrid.close()
        strong.close()
