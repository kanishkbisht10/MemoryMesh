"""GitHub connector: parses PR/push webhook payloads and exported PR JSON."""

from __future__ import annotations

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


class GitHubConnector:
    name = "github"

    def parse(self, raw: str | Path | dict[str, Any] | list[dict[str, Any]]) -> list[IngestItem]:
        source_ref = "github_payload"
        if isinstance(raw, Path):
            source_ref = str(raw)
            data = json.loads(raw.read_text(encoding="utf-8"))
        elif isinstance(raw, str):
            data = json.loads(raw)
        else:
            data = raw

        records = data if isinstance(data, list) else [data.get("pull_request", data)]
        items: list[IngestItem] = []
        for idx, pr in enumerate(records):
            if not isinstance(pr, dict):
                continue
            # Support push commits list if present
            if "commits" in pr and isinstance(pr["commits"], list):
                for cidx, commit in enumerate(pr["commits"]):
                    msg = str(commit.get("message", "")).strip()
                    if not msg:
                        continue
                    ts = _parse_dt(commit.get("timestamp") or pr.get("head_commit", {}).get("timestamp"))
                    items.append(
                        IngestItem(
                            text=msg,
                            claims=None,
                            source="github_pr",
                            source_ref=f"{source_ref}#commit_{cidx}",
                            timestamp=ts,
                            context_hint=None,
                        )
                    )
                continue

            title = str(pr.get("title", "")).strip()
            body = str(pr.get("body", "")).strip()
            text = f"{title}. {body}".strip(". ").strip()
            if not text:
                continue

            labels = [
                str(lb.get("name", lb) if isinstance(lb, dict) else lb).lower()
                for lb in pr.get("labels", [])
            ]
            base_ref = str((pr.get("base") or {}).get("ref", "")).lower()
            ctx_hint = None
            if any("prod" in lb for lb in labels) or base_ref in {"main", "prod", "production"}:
                ctx_hint = "prod"
            elif any("staging" in lb for lb in labels) or "staging" in base_ref:
                ctx_hint = "staging"

            ts = _parse_dt(pr.get("merged_at") or pr.get("updated_at") or pr.get("created_at"))
            pr_num = pr.get("number", idx)
            items.append(
                IngestItem(
                    text=text,
                    claims=None,
                    source="github_pr",
                    source_ref=f"{source_ref}#PR-{pr_num}",
                    timestamp=ts,
                    context_hint=ctx_hint,
                )
            )
        return items
