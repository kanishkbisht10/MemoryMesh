"""Phase 4 tests: FastAPI REST endpoints, MCP tools, parity, error handling, and concurrent WAL access."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi.testclient import TestClient

from memorymesh.api import create_app
from memorymesh.mcp_server import create_mcp_server
from memorymesh.schema import CURRENT_SCHEMA_VERSION
from memorymesh.service import MemoryService


def test_api_endpoints_and_mcp_parity(tmp_path: Path, monkeypatch) -> None:
    db_path = tmp_path / "p4.db"
    cache_path = tmp_path / "cache.json"
    svc = MemoryService(db_path=db_path, cache_path=cache_path, enable_nli=False, use_live_api=False)
    app = create_app(svc)
    client = TestClient(app)
    mcp = create_mcp_server(svc)

    try:
        # 1. Health
        h = client.get("/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"
        assert h.json()["schema_version"] == CURRENT_SCHEMA_VERSION

        # 2. Ingest through REST API
        ing = client.post(
            "/ingest",
            json={
                "text": "ServerA uses Python 3.12.",
                "source": "official_doc",
                "timestamp": "2026-05-01T10:00:00",
            },
        )
        assert ing.status_code == 200
        assert ing.json()["decisions"][0]["decision"] == "CREATE"

        # 3. Retrieve via REST API and MCP tool -> identical value & provenance
        api_ret = client.get("/retrieve", params={"query": "What Python does ServerA use?", "top_k": 1})
        assert api_ret.status_code == 200
        api_item = api_ret.json()["results"][0]

        async def _call_mcp():
            tools = await mcp.list_tools()
            tool_names = {t.name for t in tools}
            assert tool_names == {"ingest_memory", "retrieve_memory", "get_review_alerts"}
            assert "resolve_dispute" not in tool_names

            res = await mcp.call_tool("retrieve_memory", {"query": "What Python does ServerA use?", "top_k": 1})
            return res

        mcp_raw = asyncio.run(_call_mcp())
        # Parse MCP response content (FastMCP/MCPServer returns CallToolResult or list of TextContent)
        content_blocks = getattr(mcp_raw, "content", mcp_raw)
        if isinstance(content_blocks, tuple):
            content_blocks = content_blocks[0]
        if isinstance(content_blocks, list) and content_blocks:
            first = content_blocks[0]
            payload = json.loads(first.text) if hasattr(first, "text") else first
            if isinstance(payload, dict) and "result" in payload:
                payload = payload["result"]
            mcp_item = payload[0] if isinstance(payload, list) else payload
        else:
            mcp_item = content_blocks
        assert mcp_item["value"] == api_item["value"]
        assert mcp_item["provenance"] == api_item["provenance"]

        # 4. Dispute via API -> Review Alerts -> Resolve via REST -> verify clean error on bad id
        client.post("/ingest", json={"text": "Platform Team owns AuthService.", "source": "engineering_email", "timestamp": "2026-04-02T10:00:00"})
        client.post("/ingest", json={"text": "Security Team owns AuthService.", "source": "jira_ticket", "timestamp": "2026-04-02T18:00:00"})
        alerts = client.get("/review-alerts").json()
        assert len(alerts["review_items"]) == 1
        dispute_item = alerts["review_items"][0]

        res_ok = client.post(
            "/review/resolve",
            json={
                "item_id": dispute_item["id"],
                "winner_node_id": dispute_item["node_ids"][1],
                "reviewer": "alice",
                "note": "Confirmed Security Team",
            },
        )
        assert res_ok.status_code == 200
        assert res_ok.json()["decision"] == "HUMAN_RESOLVE"

        # Invalid resolve returns clean 400 JSON without stack trace
        bad = client.post(
            "/review/resolve",
            json={
                "item_id": "nonexistent",
                "winner_node_id": "x",
                "reviewer": "alice",
                "note": "test",
            },
        )
        assert bad.status_code == 400
        assert "Traceback" not in bad.text

        # Diff endpoint
        diff_resp = client.get("/diff", params={"date_a": "2026-01-01", "date_b": "2026-12-31"})
        assert diff_resp.status_code == 200
        assert diff_resp.json()["total_entries"] >= 3

        # Optional API key enforcement
        monkeypatch.setenv("MEMORYMESH_API_KEY", "secret-123")
        unauth = client.get("/retrieve", params={"query": "ServerA"})
        assert unauth.status_code == 401
        auth = client.get("/retrieve", params={"query": "ServerA"}, headers={"X-API-Key": "secret-123"})
        assert auth.status_code == 200
    finally:
        svc.close()


def test_streamlit_service_and_api_share_wal_db_without_locks(tmp_path: Path) -> None:
    db_path = tmp_path / "shared_wal.db"
    cache_path = tmp_path / "cache.json"
    ui_svc = MemoryService(db_path=db_path, cache_path=cache_path, enable_nli=False, use_live_api=False)
    api_svc = MemoryService(db_path=db_path, cache_path=cache_path, enable_nli=False, use_live_api=False)
    client = TestClient(create_app(api_svc))
    try:
        ui_svc.ingest_message("ServerA uses Python 3.11.", "official_doc", "2026-02-01T09:00:00", "u1")
        r = client.post(
            "/ingest",
            json={"text": "ServerA upgraded to Python 3.12.", "source": "terraform_config", "timestamp": "2026-05-01T09:00:00"},
        )
        assert r.status_code == 200
        assert r.json()["decisions"][0]["decision"] == "REPLACE"
        hits = ui_svc.retrieve("What Python does ServerA use?", top_k=1)
        assert hits[0].node.value == "Python 3.12"
    finally:
        ui_svc.close()
        api_svc.close()
