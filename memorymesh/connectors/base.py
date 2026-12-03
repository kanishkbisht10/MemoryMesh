"""Base connector interface and normalized IngestItem dataclass."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional, Protocol


@dataclass
class IngestItem:
    text: Optional[str]
    claims: Optional[list[dict[str, Any]]]
    source: str
    source_ref: str
    timestamp: datetime
    context_hint: Optional[str] = None


class Connector(Protocol):
    name: str

    def parse(self, raw: Any) -> list[IngestItem]:
        ...
