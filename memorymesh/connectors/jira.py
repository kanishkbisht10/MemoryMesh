"""Jira connector: parses Jira JSON or CSV exports into IngestItems."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from memorymesh.connectors.base import IngestItem


def _parse_dt(raw: Any) -> datetime:
    if not raw:
        return datetime.utcnow().replace(microsecond=0)
    s = str(raw).strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(s)
    return dt.replace(tzinfo=None)


class JiraConnector:
    name = "jira"

    def parse(self, raw: str | Path | list[dict[str, Any]] | dict[str, Any]) -> list[IngestItem]:
        source_ref = "jira_export"
        rows: list[dict[str, Any]] = []

        if isinstance(raw, Path):
            source_ref = str(raw)
            content = raw.read_text(encoding="utf-8")
            if raw.suffix.lower() == ".csv":
                rows = list(csv.DictReader(io.StringIO(content)))
            else:
                loaded = json.loads(content)
                rows = loaded.get("issues", loaded) if isinstance(loaded, dict) else loaded
        elif isinstance(raw, str):
            stripped = raw.strip()
            if stripped.startswith("{") or stripped.startswith("["):
                loaded = json.loads(stripped)
                rows = loaded.get("issues", loaded) if isinstance(loaded, dict) else loaded
            else:
                rows = list(csv.DictReader(io.StringIO(stripped)))
        elif isinstance(raw, dict):
            rows = raw.get("issues", [raw])
        else:
            rows = list(raw)

        items: list[IngestItem] = []
        for idx, row in enumerate(rows):
            fields = row.get("fields", row) if isinstance(row, dict) else {}
            key = str(row.get("key") or fields.get("key") or f"JIRA-{idx}")
            summary = str(fields.get("summary") or "").strip()
            description = str(fields.get("description") or "").strip()
            status = fields.get("status")
            if isinstance(status, dict):
                status = status.get("name", "")
            assignee = fields.get("assignee")
            if isinstance(assignee, dict):
                assignee = assignee.get("displayName", "")

            parts = [p for p in [summary, description] if p]
            if assignee:
                parts.append(f"Assignee: {assignee}")
            if status:
                parts.append(f"Status: {status}")
            text = ". ".join(parts).strip()
            if not text:
                continue

            ts = _parse_dt(
                fields.get("resolutiondate") or fields.get("updated") or fields.get("created")
            )
            env = str(fields.get("environment") or "").lower()
            ctx_hint = "prod" if "prod" in env else ("staging" if "staging" in env else None)
            items.append(
                IngestItem(
                    text=text,
                    claims=None,
                    source="jira_ticket",
                    source_ref=f"{source_ref}#{key}",
                    timestamp=ts,
                    context_hint=ctx_hint,
                )
            )
        return items
