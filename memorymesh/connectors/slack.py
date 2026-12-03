"""Slack connector: parses standard Slack export JSON (lowest reliability tier)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from memorymesh.connectors.base import IngestItem


def _slack_ts_to_dt(raw_ts: Any) -> datetime:
    if raw_ts is None:
        return datetime.utcnow().replace(microsecond=0)
    s = str(raw_ts).strip()
    try:
        epoch = float(s)
        return datetime.fromtimestamp(epoch, tz=timezone.utc).replace(tzinfo=None, microsecond=0)
    except ValueError:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)


class SlackConnector:
    name = "slack"

    def parse(self, raw: str | Path | dict[str, Any] | list[dict[str, Any]]) -> list[IngestItem]:
        source_ref = "slack_export"
        if isinstance(raw, Path):
            source_ref = str(raw)
            data = json.loads(raw.read_text(encoding="utf-8"))
        elif isinstance(raw, str):
            data = json.loads(raw)
        else:
            data = raw

        items: list[IngestItem] = []
        if isinstance(data, dict) and "channels" in data:
            channels = data["channels"]
        elif isinstance(data, dict) and "messages" in data:
            channels = [{"name": data.get("channel", "general"), "messages": data["messages"]}]
        elif isinstance(data, list):
            channels = [{"name": "general", "messages": data}]
        else:
            channels = []

        for ch in channels:
            ch_name = str(ch.get("name", "general"))
            for idx, msg in enumerate(ch.get("messages", [])):
                text = str(msg.get("text", "")).strip()
                if not text:
                    continue
                ts = _slack_ts_to_dt(msg.get("ts") or msg.get("timestamp"))
                ctx_hint = "prod" if "prod" in ch_name.lower() else (
                    "staging" if "staging" in ch_name.lower() else None
                )
                items.append(
                    IngestItem(
                        text=text,
                        claims=None,
                        source="slack_message",
                        source_ref=f"{source_ref}#{ch_name}:{msg.get('ts', idx)}",
                        timestamp=ts,
                        context_hint=ctx_hint,
                    )
                )
        return items
