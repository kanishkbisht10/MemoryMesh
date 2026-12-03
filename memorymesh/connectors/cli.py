"""CLI for idempotent ingestion from Slack, GitHub, Jira, and Terraform exports."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from memorymesh.config import CACHE_PATH, DB_PATH
from memorymesh.connectors.github import GitHubConnector
from memorymesh.connectors.jira import JiraConnector
from memorymesh.connectors.slack import SlackConnector
from memorymesh.connectors.terraform import TerraformConnector
from memorymesh.service import MemoryService

CONNECTOR_REGISTRY = {
    "terraform": TerraformConnector,
    "github": GitHubConnector,
    "jira": JiraConnector,
    "slack": SlackConnector,
}


def run_connector_cli(
    connector_name: str,
    file_path: Path,
    dry_run: bool = False,
    db_path: Path | str = DB_PATH,
    cache_path: Path | str = CACHE_PATH,
    use_live_api: bool = True,
) -> dict[str, Any]:
    if connector_name not in CONNECTOR_REGISTRY:
        raise ValueError(f"Unknown connector '{connector_name}'. Choose from: {list(CONNECTOR_REGISTRY)}")
    if not file_path.exists():
        raise FileNotFoundError(f"Input file not found: {file_path}")

    raw_bytes = file_path.read_bytes()
    payload_hash = hashlib.sha256(f"{connector_name}::".encode("utf-8") + raw_bytes).hexdigest()
    connector = CONNECTOR_REGISTRY[connector_name]()
    items = connector.parse(file_path)

    if dry_run:
        return {
            "connector": connector_name,
            "file": str(file_path),
            "dry_run": True,
            "payload_hash": payload_hash,
            "would_ingest": len(items),
            "items": [
                {
                    "source": it.source,
                    "source_ref": it.source_ref,
                    "timestamp": it.timestamp.isoformat(),
                    "context_hint": it.context_hint,
                    "claims": it.claims,
                    "text": it.text,
                }
                for it in items
            ],
        }

    svc = MemoryService(db_path=db_path, cache_path=cache_path, enable_nli=False, use_live_api=use_live_api)
    try:
        if svc.store.has_connector_run(payload_hash):
            return {
                "connector": connector_name,
                "file": str(file_path),
                "dry_run": False,
                "skipped_duplicate": True,
                "items_ingested": 0,
                "decisions": [],
            }

        decisions = svc.ingest_connector_items(items)
        svc.store.record_connector_run(
            connector_name=connector_name,
            source_ref=str(file_path),
            payload_hash=payload_hash,
            items_ingested=len(items),
        )
        return {
            "connector": connector_name,
            "file": str(file_path),
            "dry_run": False,
            "skipped_duplicate": False,
            "items_ingested": len(items),
            "decisions": [d.to_dict() for d in decisions],
        }
    finally:
        svc.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="MemoryMesh Connector CLI")
    parser.add_argument("connector", choices=sorted(CONNECTOR_REGISTRY.keys()))
    parser.add_argument("--file", required=True, help="Path to export/state file")
    parser.add_argument("--dry-run", action="store_true", help="Print items without ingesting")
    parser.add_argument("--db", default=str(DB_PATH), help="SQLite database path")
    parser.add_argument("--offline", action="store_true", help="Disable live LLM API calls")
    args = parser.parse_args()

    result = run_connector_cli(
        connector_name=args.connector,
        file_path=Path(args.file),
        dry_run=args.dry_run,
        db_path=args.db,
        use_live_api=not args.offline,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
