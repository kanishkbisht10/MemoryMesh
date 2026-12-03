"""Phase 6 tests: non-destructive epoch consolidation and graph health checks."""

from __future__ import annotations

import json
from pathlib import Path

from memorymesh.config import CONSTRAINTS_PATH, QUESTIONS_PATH, SCENARIO_PATH
from memorymesh.service import MemoryService


def test_consolidation_dry_run_and_non_destructive_invariants(tmp_path: Path) -> None:
    messages = json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
    cache_copy = tmp_path / "cache.json"
    cache_copy.write_text(Path("data/extraction_cache.json").read_text(encoding="utf-8"), encoding="utf-8")

    service = MemoryService(
        db_path=tmp_path / "p6.db",
        cache_path=cache_copy,
        enable_nli=False,
        use_live_api=False,
    )
    try:
        service.load_constraints(CONSTRAINTS_PATH)
        service.ingest_scenario(messages, reset=True)

        health_before = service.get_graph_health()
        assert health_before["cycle_count"] == 0

        bench_before = service.run_benchmark(messages, QUESTIONS_PATH, save_path=None)
        diff_before = service.diff_between("2026-01-01", "2026-06-01")
        as_of_mar_before = service.retrieve(
            "What Python does ServerA use?",
            as_of="2026-03-15T00:00:00",
            top_k=1,
        )

        # 1. Dry run changes nothing
        dry = service.consolidate(dry_run=True, reference_time="2026-07-01T00:00:00")
        assert dry["dry_run"] is True
        assert dry["candidates_count"] >= 2
        assert service.list_epoch_summaries() == []
        assert all(m.consolidated_into is None for m in service.list_memories())

        # 2. Apply consolidation
        applied = service.consolidate(dry_run=False, reference_time="2026-07-01T00:00:00")
        assert applied["dry_run"] is False
        assert applied["consolidated_count"] >= 2

        summaries = service.list_epoch_summaries()
        assert len(summaries) == applied["consolidated_count"]

        # Every original node is preserved and recoverable from its epoch summary
        for s in summaries:
            for nid in s["node_ids"]:
                node = service.get_memory(nid)
                assert node is not None
                assert node.consolidated_into == s["id"]

        # 3. Benchmark, diff view, and as_of queries are IDENTICAL after consolidation
        bench_after = service.run_benchmark(messages, QUESTIONS_PATH, save_path=None)
        diff_after = service.diff_between("2026-01-01", "2026-06-01")
        as_of_mar_after = service.retrieve(
            "What Python does ServerA use?",
            as_of="2026-03-15T00:00:00",
            top_k=1,
        )

        assert bench_after["memorymesh_correct"] == bench_before["memorymesh_correct"] == 30
        assert diff_after["total_entries"] == diff_before["total_entries"]
        assert diff_after["snapshot_delta"] == diff_before["snapshot_delta"]
        assert as_of_mar_after[0].node.id == as_of_mar_before[0].node.id
        assert as_of_mar_after[0].node.value == as_of_mar_before[0].node.value
    finally:
        service.close()
