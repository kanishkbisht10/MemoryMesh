"""Phase 4: MCP server wrapping MemoryService (read/ingest/alerts only; dispute resolution stays REST-only)."""

from __future__ import annotations

from typing import Any, Optional

from mcp.server.mcpserver import MCPServer

from memorymesh.config import CACHE_PATH, DB_PATH
from memorymesh.service import MemoryService


def create_mcp_server(service: Optional[MemoryService] = None) -> MCPServer:
    mcp = MCPServer("MemoryMesh")
    _holder: dict[str, Optional[MemoryService]] = {"svc": service}

    def get_svc() -> MemoryService:
        if _holder["svc"] is None:
            _holder["svc"] = MemoryService(db_path=DB_PATH, cache_path=CACHE_PATH)
        return _holder["svc"]

    @mcp.tool()
    def ingest_memory(
        text: str,
        source: str,
        timestamp: str,
        message_id: str = "",
    ) -> list[dict[str, Any]]:
        """Ingest a statement into MemoryMesh with source reliability and timestamp."""
        recs = get_svc().ingest_message(
            text=text,
            source=source,
            timestamp=timestamp,
            message_id=message_id,
        )
        return [r.to_dict() for r in recs]

    @mcp.tool()
    def retrieve_memory(
        query: str,
        as_of: Optional[str] = None,
        context: Optional[str] = None,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Retrieve ranked, conflict-aware memories with optional as_of time-travel and context."""
        hits = get_svc().retrieve(query=query, as_of=as_of, context=context, top_k=top_k)
        return [
            {
                "id": h.node.id,
                "subject": h.node.subject,
                "attribute": h.node.attribute,
                "value": h.node.value,
                "context": h.node.context,
                "status": h.node.status,
                "source": h.node.source,
                "confidence": h.node.confidence,
                "temporal_confidence": h.temporal_confidence,
                "score": h.score,
                "valid_from": h.node.valid_from,
                "valid_to": h.node.valid_to,
                "needs_review": h.node.needs_review,
                "review_state": h.node.review_state,
                "provenance": h.provenance_summary,
            }
            for h in hits
        ]

    @mcp.tool()
    def get_review_alerts() -> dict[str, Any]:
        """List open human-review items and cross-entity constraint alerts."""
        return get_svc().get_review_alerts()

    return mcp


if __name__ == "__main__":
    server = create_mcp_server()
    server.run()
