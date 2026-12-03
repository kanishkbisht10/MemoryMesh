"""Phase 0 tests: WAL + concurrent writes, schema migrations, cycle guard, and benchmark regression."""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path

from memorymesh.config import QUESTIONS_PATH, SCENARIO_PATH
from memorymesh.graph_guard import find_cycles, would_create_cycle
from memorymesh.schema import CURRENT_SCHEMA_VERSION, MemoryNode, MemoryStore
from memorymesh.service import MemoryService


def _make_node(node_id: str, subject: str, attr: str = "version", val: str = "1.0") -> MemoryNode:
    return MemoryNode(
        id=node_id,
        subject=subject,
        attribute=attr,
        value=val,
        context="global",
        valid_from="2026-01-01T00:00:00",
        valid_to=None,
        source="official_doc",
        source_reliability=0.95,
        confidence=0.95,
        status="current",
        created_at="2026-01-01T00:00:00",
    )


def test_wal_and_concurrent_writes(tmp_path: Path) -> None:
    db_path = tmp_path / "concurrent.db"
    store1 = MemoryStore(db_path)
    store2 = MemoryStore(db_path)
    errors: list[Exception] = []

    mode = store1.conn.execute("PRAGMA journal_mode").fetchone()[0]
    assert str(mode).lower() == "wal"

    def writer(store: MemoryStore, prefix: str, count: int) -> None:
        try:
            for i in range(count):
                store.add_memory(_make_node(f"{prefix}_{i}", f"Svc_{prefix}_{i}"))
        except Exception as exc:
            errors.append(exc)

    t1 = threading.Thread(target=writer, args=(store1, "t1", 25))
    t2 = threading.Thread(target=writer, args=(store2, "t2", 25))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert errors == []
    assert len(store1.list_memories()) == 50
    store1.close()
    store2.close()


def test_cycle_guard_rejects_and_logs(tmp_path: Path) -> None:
    store = MemoryStore(tmp_path / "cycles.db")
    try:
        for nid in ("A", "B", "C"):
            store.add_memory(_make_node(nid, f"Node{nid}"))

        e1 = store.add_edge("A", "B", "depends_on", "A depends on B", "2026-01-01T00:00:00")
        e2 = store.add_edge("B", "C", "depends_on", "B depends on C", "2026-01-01T00:01:00")
        assert e1 is not None and e2 is not None
        assert would_create_cycle(store.graph, "C", "A") is True

        # Attempt cyclic edge C -> A
        e3 = store.add_edge("C", "A", "depends_on", "Cyclic edge", "2026-01-01T00:02:00")
        assert e3 is None
        assert find_cycles(store.graph) == []

        decisions = store.list_decisions()
        assert any(d.decision == "CYCLE_REJECTED" for d in decisions)
    finally:
        store.close()


def test_iterative_propagation_survives_corrupted_cycle(tmp_path: Path) -> None:
    db_path = tmp_path / "corrupt_cycle.db"
    store = MemoryStore(db_path)
    try:
        for nid in ("A", "B"):
            store.add_memory(_make_node(nid, f"Node{nid}"))
        # Force a cyclic edge directly in SQL bypassing guard
        store.conn.execute(
            "INSERT INTO edges (id, source_id, target_id, edge_type, reason, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("e_ab", "A", "B", "depends_on", "legacy", "2026-01-01T00:00:00"),
        )
        store.conn.execute(
            "INSERT INTO edges (id, source_id, target_id, edge_type, reason, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("e_ba", "B", "A", "depends_on", "legacy", "2026-01-01T00:00:00"),
        )
        store.conn.commit()
        store.rebuild_graph()
        deps = store.get_dependent_memories("A")
        assert deps == ["B"]
    finally:
        store.close()


def test_v1_database_migration_preserves_data(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy_v1.db"
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        """
        CREATE TABLE memories (
            id TEXT PRIMARY KEY,
            subject TEXT NOT NULL,
            attribute TEXT NOT NULL,
            value TEXT NOT NULL,
            context TEXT NOT NULL,
            valid_from TEXT NOT NULL,
            valid_to TEXT,
            source TEXT NOT NULL,
            source_reliability REAL NOT NULL,
            confidence REAL NOT NULL,
            status TEXT NOT NULL,
            depends_on TEXT NOT NULL,
            corroborating_sources TEXT NOT NULL,
            needs_review INTEGER NOT NULL DEFAULT 0,
            review_reason TEXT NOT NULL DEFAULT '',
            raw_text TEXT NOT NULL DEFAULT '',
            message_id TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        "INSERT INTO memories VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "mem_legacy_1",
            "ServerA",
            "python_version",
            "Python 3.10",
            "global",
            "2026-01-10T09:00:00",
            None,
            "official_doc",
            0.95,
            0.95,
            "current",
            "[]",
            '["official_doc"]',
            1,
            "Legacy review flag",
            "ServerA uses Python 3.10",
            "m1",
            "2026-01-10T09:00:00",
        ),
    )
    conn.execute("PRAGMA user_version = 0")
    conn.commit()
    conn.close()

    upgraded = MemoryStore(db_path)
    try:
        assert upgraded.get_schema_version() == CURRENT_SCHEMA_VERSION
        node = upgraded.get_memory("mem_legacy_1")
        assert node is not None
        assert node.value == "Python 3.10"
        assert node.needs_review is True
        assert node.review_state == "needs_review"
        assert node.dependency_keys == []
        assert upgraded.list_review_items(status=None) == []
    finally:
        upgraded.close()


def test_benchmark_regression_via_service(tmp_path: Path) -> None:
    messages = json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
    cache_copy = tmp_path / "cache.json"
    cache_copy.write_text(Path("data/extraction_cache.json").read_text(encoding="utf-8"), encoding="utf-8")

    service = MemoryService(
        db_path=tmp_path / "reg.db",
        cache_path=cache_copy,
        enable_nli=False,
        use_live_api=False,
    )
    try:
        service.ingest_scenario(messages, reset=True)
        summary = service.run_benchmark(messages, QUESTIONS_PATH, save_path=None)
        assert summary["memorymesh_correct"] == 30
        assert summary["naive_rag_correct"] < summary["memorymesh_correct"]
    finally:
        service.close()
