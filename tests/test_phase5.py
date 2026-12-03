"""Phase 5 tests: ingestion connectors, Terraform vs Slack precedence, CLI idempotency, and batch API."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from memorymesh.api import create_app
from memorymesh.connectors import GitHubConnector, JiraConnector, SlackConnector, TerraformConnector
from memorymesh.connectors.cli import run_connector_cli
from memorymesh.service import MemoryService

FIXTURES = Path("data/fixtures")


def test_all_connectors_parse_fixtures() -> None:
    tf_items = TerraformConnector().parse(FIXTURES / "terraform_sample.tfstate")
    assert len(tf_items) == 2
    assert tf_items[0].claims is not None
    assert tf_items[0].source == "terraform_config"

    tf_hcl_items = TerraformConnector().parse(FIXTURES / "terraform_sample.tf")
    assert len(tf_hcl_items) == 1
    assert tf_hcl_items[0].claims[0]["subject"] == "ServerB"

    gh_items = GitHubConnector().parse(FIXTURES / "github_pr_sample.json")
    assert len(gh_items) == 1
    assert gh_items[0].source == "github_pr"

    jira_items = JiraConnector().parse(FIXTURES / "jira_sample.json")
    assert len(jira_items) == 1
    assert jira_items[0].source == "jira_ticket"

    slack_items = SlackConnector().parse(FIXTURES / "slack_sample.json")
    assert len(slack_items) == 1
    assert slack_items[0].source == "slack_message"


def test_terraform_beats_slack_and_cli_is_idempotent(tmp_path: Path) -> None:
    db_path = tmp_path / "p5.db"
    cache_path = tmp_path / "cache.json"

    # 1. Dry run ingests nothing
    dry = run_connector_cli(
        "terraform",
        FIXTURES / "terraform_sample.tfstate",
        dry_run=True,
        db_path=db_path,
        cache_path=cache_path,
        use_live_api=False,
    )
    assert dry["dry_run"] is True
    assert dry["would_ingest"] == 2

    # 2. Ingest older Slack message first
    slack_run = run_connector_cli(
        "slack",
        FIXTURES / "slack_sample.json",
        dry_run=False,
        db_path=db_path,
        cache_path=cache_path,
        use_live_api=False,
    )
    assert slack_run["items_ingested"] == 1

    # 3. Ingest Terraform state -> Terraform wins (REPLACE) over Slack
    tf_run = run_connector_cli(
        "terraform",
        FIXTURES / "terraform_sample.tfstate",
        dry_run=False,
        db_path=db_path,
        cache_path=cache_path,
        use_live_api=False,
    )
    assert tf_run["items_ingested"] == 2
    assert any(d["decision"] == "REPLACE" for d in tf_run["decisions"])

    # 4. Re-running the same Terraform file ingests NOTHING (idempotent hash check)
    tf_repeat = run_connector_cli(
        "terraform",
        FIXTURES / "terraform_sample.tfstate",
        dry_run=False,
        db_path=db_path,
        cache_path=cache_path,
        use_live_api=False,
    )
    assert tf_repeat["skipped_duplicate"] is True
    assert tf_repeat["items_ingested"] == 0

    # Verify ServerA current value is Terraform's Python 3.13
    svc = MemoryService(db_path=db_path, cache_path=cache_path, enable_nli=False, use_live_api=False)
    try:
        hits = svc.retrieve("What Python does ServerA use?", top_k=1)
        assert hits[0].node.value == "Python 3.13"
        assert hits[0].node.source == "terraform_config"
    finally:
        svc.close()


def test_batch_ingest_api_endpoint(tmp_path: Path) -> None:
    svc = MemoryService(
        db_path=tmp_path / "p5_batch.db",
        cache_path=tmp_path / "cache.json",
        enable_nli=False,
        use_live_api=False,
    )
    client = TestClient(create_app(svc))
    try:
        resp = client.post(
            "/ingest/batch",
            json={
                "items": [
                    {
                        "source": "terraform_config",
                        "timestamp": "2026-06-01T10:00:00",
                        "claims": [
                            {
                                "subject": "ServerA",
                                "attribute": "python_version",
                                "value": "Python 3.13",
                                "time": "2026-06-01T10:00:00",
                                "context": "global",
                            }
                        ],
                    },
                    {
                        "source": "slack_message",
                        "timestamp": "2026-06-02T10:00:00",
                        "text": "ServerA uses Python 3.9.",
                    },
                ]
            },
        )
        assert resp.status_code == 200
        decisions = [d["decision"] for d in resp.json()["decisions"]]
        assert decisions == ["CREATE", "REJECT"]
    finally:
        svc.close()
