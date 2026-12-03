"""Phase 2 tests: two-point time-diff audit view and snapshot agreement."""

from __future__ import annotations

import json
from pathlib import Path

from memorymesh.config import SCENARIO_PATH
from memorymesh.diffing import diff_to_csv, diff_to_markdown
from memorymesh.service import MemoryService


def test_diff_full_range_lists_every_decision_once_and_empty_when_equal(tmp_path: Path) -> None:
    messages = json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
    cache_copy = tmp_path / "cache.json"
    cache_copy.write_text(Path("data/extraction_cache.json").read_text(encoding="utf-8"), encoding="utf-8")

    service = MemoryService(
        db_path=tmp_path / "p2.db",
        cache_path=cache_copy,
        enable_nli=False,
        use_live_api=False,
    )
    try:
        records = service.ingest_scenario(messages, reset=True)
        diff_full = service.diff_between("2026-01-01", "2026-06-01")

        # Every decision appears exactly once
        assert diff_full["total_entries"] == len(records)
        entry_ids = [e["decision_id"] for e in diff_full["entries"]]
        assert len(entry_ids) == len(set(entry_ids)) == len(records)
        grouped_total = sum(len(v) for v in diff_full["groups"].values())
        assert grouped_total == len(records)

        # Equal dates produce empty diff
        diff_eq = service.diff_between("2026-03-01", "2026-03-01")
        assert diff_eq["total_entries"] == 0
        assert diff_eq["entries"] == []

        # Exports work cleanly
        assert "MemoryMesh Audit Changelog" in diff_to_markdown(diff_full)
        assert "decision_id" not in diff_to_csv(diff_full)  # header starts with timestamp
        assert "timestamp,ingested_at,group,decision" in diff_to_csv(diff_full)
    finally:
        service.close()


def test_diff_snapshots_agree_with_as_of_retrieval(tmp_path: Path) -> None:
    messages = json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
    cache_copy = tmp_path / "cache.json"
    cache_copy.write_text(Path("data/extraction_cache.json").read_text(encoding="utf-8"), encoding="utf-8")

    service = MemoryService(
        db_path=tmp_path / "p2_snap.db",
        cache_path=cache_copy,
        enable_nli=False,
        use_live_api=False,
    )
    try:
        service.ingest_scenario(messages, reset=True)
        date_a = "2026-01-20"
        date_b = "2026-05-15"
        diff_res = service.diff_between(date_a, date_b, filters={"entities": ["ServerA"]})

        snap_a_vals = {n["value"] for n in diff_res["snapshot_a"]}
        snap_b_vals = {n["value"] for n in diff_res["snapshot_b"]}

        ret_a = service.retrieve("What Python does ServerA use?", as_of=f"{date_a}T00:00:00", top_k=1)
        ret_b = service.retrieve("What Python does ServerA use?", as_of=f"{date_b}T23:59:59", top_k=1)

        assert ret_a[0].node.value in snap_a_vals
        assert ret_b[0].node.value in snap_b_vals
        assert snap_a_vals != snap_b_vals
        assert len(diff_res["snapshot_delta"]["changed"]) == 1
    finally:
        service.close()
