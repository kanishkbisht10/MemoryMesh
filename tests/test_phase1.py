"""Phase 1 tests: human review queue actions and out-of-order dependency resolution."""

from __future__ import annotations

from pathlib import Path

from memorymesh.service import MemoryService


def test_resolve_dispute_updates_retrieval_and_as_of(tmp_path: Path) -> None:
    service = MemoryService(
        db_path=tmp_path / "p1_dispute.db",
        cache_path=tmp_path / "cache.json",
        enable_nli=False,
        use_live_api=False,
    )
    try:
        service.ingest_message("Platform Team owns AuthService.", "engineering_email", "2026-04-02T10:00:00", "d1")
        service.ingest_message("Security Team owns AuthService.", "jira_ticket", "2026-04-02T18:00:00", "d2")

        open_items = service.list_review_items(status="open")
        disputes = [i for i in open_items if i.item_type == "dispute"]
        assert len(disputes) == 1
        item = disputes[0]
        assert len(item.node_ids) == 2

        sec_node_id = next(
            nid for nid in item.node_ids if service.get_memory(nid).value == "Security Team"
        )
        rec = service.resolve_dispute(
            item_id=item.id,
            winner_node_id=sec_node_id,
            reviewer="alice",
            note="Security Team took ownership in Q2",
            decision_time="2026-04-10T12:00:00",
        )
        assert rec.decision == "HUMAN_RESOLVE"

        # Current retrieval returns only Security Team
        now_hits = service.retrieve("Who owns AuthService?", top_k=2)
        assert len(now_hits) == 1
        assert now_hits[0].node.value == "Security Team"
        assert now_hits[0].node.status == "current"

        # As-of AFTER decision time returns Security Team
        after_hits = service.retrieve("Who owns AuthService?", as_of="2026-04-12T00:00:00", top_k=2)
        assert len(after_hits) == 1
        assert after_hits[0].node.value == "Security Team"

        # As-of BEFORE decision time still reflects both facts existing in that interval
        before_hits = service.retrieve("Who owns AuthService?", as_of="2026-04-05T00:00:00", top_k=2)
        assert {h.node.value for h in before_hits} == {"Platform Team", "Security Team"}
    finally:
        service.close()


def test_verify_and_reanchor_flagged_dependent(tmp_path: Path) -> None:
    service = MemoryService(
        db_path=tmp_path / "p1_verify.db",
        cache_path=tmp_path / "cache.json",
        enable_nli=False,
        use_live_api=False,
    )
    try:
        service.pipeline.extractor.cache["id:up1"] = [
            {
                "subject": "ServerA",
                "attribute": "python_version",
                "value": "Python 3.11",
                "time": "2026-01-10T09:00:00",
                "context": "global",
                "certainty": 0.95,
                "depends_on": [],
            }
        ]
        service.pipeline.extractor.cache["id:dep1"] = [
            {
                "subject": "WorkerPool",
                "attribute": "celery_version",
                "value": "Celery 5.2",
                "time": "2026-02-01T09:00:00",
                "context": "global",
                "certainty": 0.92,
                "depends_on": ["ServerA:python_version"],
            }
        ]
        service.pipeline.extractor.cache["id:dep2"] = [
            {
                "subject": "BillingAPI",
                "attribute": "sdk_version",
                "value": "v2.1",
                "time": "2026-02-02T09:00:00",
                "context": "global",
                "certainty": 0.92,
                "depends_on": ["ServerA:python_version"],
            }
        ]
        service.ingest_message("ServerA uses Python 3.11", "official_doc", "2026-01-10T09:00:00", "up1")
        service.ingest_message("WorkerPool uses Celery 5.2", "runbook", "2026-02-01T09:00:00", "dep1")
        service.ingest_message("BillingAPI uses v2.1", "runbook", "2026-02-02T09:00:00", "dep2")

        # Upgrade ServerA -> flags both dependents
        rep = service.ingest_message("ServerA upgraded to Python 3.12.", "terraform_config", "2026-03-01T09:00:00", "up2")
        new_up_id = rep[0].new_memory_id
        assert len(rep[0].flagged_dependents) == 2

        worker = next(m for m in service.list_memories() if m.subject == "WorkerPool")
        billing = next(m for m in service.list_memories() if m.subject == "BillingAPI")
        assert worker.needs_review is True and billing.needs_review is True

        # Action 1: Verify WorkerPool
        v_rec = service.verify_node(worker.id, reviewer="bob", note="Verified on Python 3.12")
        assert v_rec.decision == "HUMAN_VERIFY"
        worker_after = service.get_memory(worker.id)
        assert worker_after.needs_review is False
        assert worker_after.review_state == "verified"

        # Action 2: Re-anchor BillingAPI to new ServerA node
        r_rec = service.reanchor_dependency(billing.id, new_up_id, reviewer="carol", note="Linked to Python 3.12")
        assert r_rec.decision == "HUMAN_REANCHOR"
        billing_after = service.get_memory(billing.id)
        assert billing_after.needs_review is False
        assert billing_after.review_state == "verified"
        assert new_up_id in billing_after.depends_on

        decisions = [d.decision for d in service.list_decisions()]
        assert "HUMAN_VERIFY" in decisions
        assert "HUMAN_REANCHOR" in decisions
        assert service.list_review_items(status="open") == []
    finally:
        service.close()


def test_out_of_order_dependency_links_when_upstream_arrives(tmp_path: Path) -> None:
    service = MemoryService(
        db_path=tmp_path / "p1_ooo.db",
        cache_path=tmp_path / "cache.json",
        enable_nli=False,
        use_live_api=False,
    )
    try:
        # Dependent ingested FIRST before PaymentsDB exists
        service.pipeline.extractor.cache["id:dep_first"] = [
            {
                "subject": "BillingAPI",
                "attribute": "sdk_dependency",
                "value": "pg-adapter",
                "time": "2026-01-15T09:00:00",
                "context": "global",
                "certainty": 0.94,
                "depends_on": ["PaymentsDB:database_engine"],
            }
        ]
        service.ingest_message("BillingAPI uses pg-adapter", "terraform_config", "2026-01-15T09:00:00", "dep_first")
        billing = service.list_memories()[0]
        assert billing.dependency_keys == ["PaymentsDB:database_engine"]
        assert billing.depends_on == []

        # Now upstream PaymentsDB arrives LATER
        service.pipeline.extractor.cache["id:up_later"] = [
            {
                "subject": "PaymentsDB",
                "attribute": "database_engine",
                "value": "PostgreSQL 14",
                "time": "2026-01-20T09:00:00",
                "context": "global",
                "certainty": 0.95,
                "depends_on": [],
            }
        ]
        up_rec = service.ingest_message("PaymentsDB runs PostgreSQL 14", "official_doc", "2026-01-20T09:00:00", "up_later")
        up_id = up_rec[0].new_memory_id

        billing_linked = service.get_memory(billing.id)
        assert up_id in billing_linked.depends_on

        # Updating PaymentsDB later must now flag BillingAPI
        service.pipeline.extractor.cache["id:up_upgrade"] = [
            {
                "subject": "PaymentsDB",
                "attribute": "database_engine",
                "value": "PostgreSQL 16",
                "time": "2026-03-01T09:00:00",
                "context": "global",
                "certainty": 0.95,
                "depends_on": [],
            }
        ]
        rep = service.ingest_message("PaymentsDB upgraded to PostgreSQL 16", "official_doc", "2026-03-01T09:00:00", "up_upgrade")
        assert billing.id in rep[0].flagged_dependents
    finally:
        service.close()
