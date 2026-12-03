"""Phase 3 tests: cross-entity compatibility constraints raise, deduplicate, unknown-safe, and auto-clear."""

from __future__ import annotations

import json
from pathlib import Path

from memorymesh.config import CONSTRAINTS_PATH, SCENARIO_PATH
from memorymesh.constraints import evaluate_values
from memorymesh.service import MemoryService


def test_constraint_raises_and_auto_clears_in_demo_scenario(tmp_path: Path) -> None:
    messages = json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
    cache_copy = tmp_path / "cache.json"
    cache_copy.write_text(Path("data/extraction_cache.json").read_text(encoding="utf-8"), encoding="utf-8")

    service = MemoryService(
        db_path=tmp_path / "p3_demo.db",
        cache_path=cache_copy,
        enable_nli=False,
        use_live_api=False,
    )
    try:
        service.load_constraints(CONSTRAINTS_PATH)
        service.ingest_scenario(messages, reset=True)

        # In the full scenario: msg_40 updates ServerA -> 3.12 (raises alert), msg_46 updates BillingAPI -> 3.12 (clears alert)
        all_alerts = service.list_constraint_alerts(status=None)
        assert len(all_alerts) == 1
        assert all_alerts[0].constraint_id == "billing-python-compat"
        assert all_alerts[0].status == "resolved"
        assert all_alerts[0].resolved_at == "2026-05-22T10:00:00"
        assert service.list_constraint_alerts(status="open") == []

        alert_logs = [d for d in service.list_decisions() if d.decision == "CONSTRAINT_ALERT"]
        assert len(alert_logs) == 2  # 1 raised + 1 auto-cleared
    finally:
        service.close()


def test_constraint_no_duplicate_alerts_and_review_alerts_api(tmp_path: Path) -> None:
    service = MemoryService(
        db_path=tmp_path / "p3_dup.db",
        cache_path=tmp_path / "cache.json",
        enable_nli=False,
        use_live_api=False,
    )
    try:
        service.load_constraints(CONSTRAINTS_PATH)
        service.pipeline.extractor.cache["id:c1"] = [
            {"subject": "BillingAPI", "attribute": "supported_python", "value": "Python 3.10", "time": "2026-01-10T09:00:00", "context": "global", "certainty": 0.95, "depends_on": []}
        ]
        service.pipeline.extractor.cache["id:c2"] = [
            {"subject": "ServerA", "attribute": "python_version", "value": "Python 3.12", "time": "2026-02-01T09:00:00", "context": "global", "certainty": 0.95, "depends_on": []}
        ]
        service.pipeline.extractor.cache["id:c3"] = [
            {"subject": "ServerA", "attribute": "python_version", "value": "Python 3.13", "time": "2026-03-01T09:00:00", "context": "global", "certainty": 0.95, "depends_on": []}
        ]

        # Missing right side -> no alert
        service.ingest_message("BillingAPI supports Python 3.10", "official_doc", "2026-01-10T09:00:00", "c1")
        assert service.list_constraint_alerts(status="open") == []

        # ServerA -> 3.12 violates 3.10 >= 3.12 -> raises 1 open alert + review item
        service.ingest_message("ServerA uses Python 3.12", "official_doc", "2026-02-01T09:00:00", "c2")
        assert len(service.list_constraint_alerts(status="open")) == 1
        alerts_bundle = service.get_review_alerts()
        assert len(alerts_bundle["constraint_alerts"]) == 1
        assert any(i["item_type"] == "constraint_alert" for i in alerts_bundle["review_items"])

        # ServerA -> 3.13 creates new node and records a new distinct violation only for new node pair,
        # while repeating the exact same pair does NOT duplicate:
        res = service.constraint_engine.evaluate_for_touched("ServerA", "python_version", "2026-02-02T09:00:00")
        assert res[0]["outcome"] == "violated"
        assert len(service.list_constraint_alerts(status="open")) == 1
    finally:
        service.close()


def test_unparseable_values_are_unknown_not_violated() -> None:
    outcome, _ = evaluate_values("not-a-version", ">=", "Python 3.12", "version")
    assert outcome == "unknown"
    outcome_num, _ = evaluate_values("unlimited", "<=", "100", "number")
    assert outcome_num == "unknown"
