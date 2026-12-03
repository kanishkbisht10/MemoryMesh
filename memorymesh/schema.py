"""Memory schema in SQLite (WAL + write lock + versioned migrations) and NetworkX graph layer."""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import networkx as nx

from memorymesh.graph_guard import would_create_cycle

VALID_STATUSES = {"current", "historical", "disputed", "rejected"}
VALID_REVIEW_STATES = {"none", "needs_review", "verified"}
VALID_DECISIONS = {
    "REPLACE",
    "MODIFY",
    "COEXIST",
    "REJECT",
    "DISPUTED",
    "CREATE",
    "HUMAN_RESOLVE",
    "HUMAN_VERIFY",
    "HUMAN_REANCHOR",
    "CONSTRAINT_ALERT",
    "CYCLE_REJECTED",
    "CONSOLIDATED",
    "RELIABILITY_UPDATE",
}

CURRENT_SCHEMA_VERSION = 6


@dataclass
class ExtractedClaim:
    subject: str
    attribute: str
    value: str
    time: str
    context: str = "global"
    certainty: float = 0.9
    depends_on: list[str] = field(default_factory=list)
    raw_text: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class MemoryNode:
    id: str
    subject: str
    attribute: str
    value: str
    context: str
    valid_from: str
    valid_to: Optional[str]
    source: str
    source_reliability: float
    confidence: float
    status: str  # current | historical | disputed | rejected
    depends_on: list[str] = field(default_factory=list)
    corroborating_sources: list[str] = field(default_factory=list)
    needs_review: bool = False
    review_reason: str = ""
    raw_text: str = ""
    message_id: str = ""
    created_at: str = ""
    dependency_keys: list[str] = field(default_factory=list)
    review_state: str = "none"  # none | needs_review | verified
    consolidated_into: Optional[str] = None

    def __post_init__(self) -> None:
        if self.needs_review and self.review_state == "none":
            self.review_state = "needs_review"
        elif self.review_state == "needs_review":
            self.needs_review = True
        elif self.review_state == "verified":
            self.needs_review = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DecisionRecord:
    id: str
    timestamp: str
    message_id: str
    source: str
    claim_summary: str
    relation: str
    decision: str
    target_memory_id: Optional[str]
    new_memory_id: Optional[str]
    explanation: str
    flagged_dependents: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ReviewItem:
    id: str
    item_type: str  # dispute | needs_review | constraint_alert
    node_ids: list[str]
    status: str  # open | resolved
    created_at: str
    resolved_at: Optional[str] = None
    reviewer: str = ""
    note: str = ""
    summary: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


def parse_iso(ts: str) -> datetime:
    cleaned = ts.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is not None:
        dt = dt.replace(tzinfo=None)
    return dt


class MemoryStore:
    """Thread-safe SQLite (WAL) storage paired with an in-memory NetworkX MultiDiGraph."""

    def __init__(self, db_path: Path | str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(
            str(self.db_path),
            check_same_thread=False,
            timeout=30.0,
        )
        self.conn.row_factory = sqlite3.Row
        with self._lock:
            self.conn.execute("PRAGMA journal_mode=WAL;")
            self.conn.execute("PRAGMA busy_timeout=5000;")
            self.conn.execute("PRAGMA synchronous=NORMAL;")
        self.graph = nx.MultiDiGraph()
        self._init_tables()
        self._run_migrations()
        self.rebuild_graph()

    def _init_tables(self) -> None:
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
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
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS edges (
                    id TEXT PRIMARY KEY,
                    source_id TEXT NOT NULL,
                    target_id TEXT NOT NULL,
                    edge_type TEXT NOT NULL,
                    reason TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS decision_log (
                    id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    message_id TEXT NOT NULL,
                    source TEXT NOT NULL,
                    claim_summary TEXT NOT NULL,
                    relation TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    target_memory_id TEXT,
                    new_memory_id TEXT,
                    explanation TEXT NOT NULL,
                    flagged_dependents TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS entity_aliases (
                    alias TEXT PRIMARY KEY,
                    canonical TEXT NOT NULL,
                    kind TEXT NOT NULL
                )
                """
            )
            self.conn.commit()

    def get_schema_version(self) -> int:
        with self._lock:
            row = self.conn.execute("PRAGMA user_version").fetchone()
            return int(row[0]) if row else 0

    def _table_columns(self, table: str) -> set[str]:
        rows = self.conn.execute(f"PRAGMA table_info({table})").fetchall()
        return {r["name"] for r in rows}

    def _run_migrations(self) -> None:
        with self._lock:
            version = self.get_schema_version()
            cur = self.conn.cursor()

            if version < 1:
                cols = self._table_columns("memories")
                if "dependency_keys" not in cols:
                    cur.execute(
                        "ALTER TABLE memories ADD COLUMN dependency_keys TEXT NOT NULL DEFAULT '[]'"
                    )
                if "review_state" not in cols:
                    cur.execute(
                        "ALTER TABLE memories ADD COLUMN review_state TEXT NOT NULL DEFAULT 'none'"
                    )
                    cur.execute(
                        "UPDATE memories SET review_state = 'needs_review' WHERE needs_review = 1"
                    )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS review_items (
                        id TEXT PRIMARY KEY,
                        item_type TEXT NOT NULL,
                        node_ids TEXT NOT NULL,
                        status TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        resolved_at TEXT,
                        reviewer TEXT NOT NULL DEFAULT '',
                        note TEXT NOT NULL DEFAULT '',
                        summary TEXT NOT NULL DEFAULT ''
                    )
                    """
                )
                cur.execute(f"PRAGMA user_version = 1")
                self.conn.commit()

            if version < 2:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS constraints (
                        id TEXT PRIMARY KEY,
                        left_subject TEXT NOT NULL,
                        left_attribute TEXT NOT NULL,
                        op TEXT NOT NULL,
                        right_subject TEXT NOT NULL,
                        right_attribute TEXT NOT NULL,
                        comparator TEXT NOT NULL,
                        severity TEXT NOT NULL DEFAULT 'medium',
                        message TEXT NOT NULL,
                        context TEXT,
                        enabled INTEGER NOT NULL DEFAULT 1,
                        created_at TEXT NOT NULL
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS constraint_alerts (
                        id TEXT PRIMARY KEY,
                        constraint_id TEXT NOT NULL,
                        status TEXT NOT NULL,
                        left_node_id TEXT,
                        right_node_id TEXT,
                        left_value TEXT,
                        right_value TEXT,
                        message TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        resolved_at TEXT
                    )
                    """
                )
                cur.execute("PRAGMA user_version = 2")
                self.conn.commit()

            if version < 3:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS connector_runs (
                        id TEXT PRIMARY KEY,
                        connector_name TEXT NOT NULL,
                        source_ref TEXT NOT NULL,
                        payload_hash TEXT NOT NULL,
                        items_ingested INTEGER NOT NULL,
                        timestamp TEXT NOT NULL
                    )
                    """
                )
                cur.execute("PRAGMA user_version = 3")
                self.conn.commit()

            if version < 4:
                cols = self._table_columns("memories")
                if "consolidated_into" not in cols:
                    cur.execute("ALTER TABLE memories ADD COLUMN consolidated_into TEXT")
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS epoch_summaries (
                        id TEXT PRIMARY KEY,
                        subject TEXT NOT NULL,
                        attribute TEXT NOT NULL,
                        context TEXT NOT NULL,
                        summary_text TEXT NOT NULL,
                        node_ids TEXT NOT NULL,
                        sources TEXT NOT NULL,
                        start_time TEXT NOT NULL,
                        end_time TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    )
                    """
                )
                cur.execute("PRAGMA user_version = 4")
                self.conn.commit()

            if version < 5:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS embeddings_cache (
                        key TEXT PRIMARY KEY,
                        text_hash TEXT NOT NULL,
                        dim INTEGER NOT NULL,
                        vector BLOB NOT NULL
                    )
                    """
                )
                cur.execute(
                    "CREATE INDEX IF NOT EXISTS idx_memories_sac ON memories(subject, attribute, context)"
                )
                cur.execute("PRAGMA user_version = 5")
                self.conn.commit()

            if version < 6:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS source_reliability_stats (
                        source_key TEXT PRIMARY KEY,
                        alpha REAL NOT NULL,
                        beta REAL NOT NULL,
                        prior_alpha REAL NOT NULL,
                        prior_beta REAL NOT NULL,
                        effective_score REAL NOT NULL,
                        updates_count INTEGER NOT NULL DEFAULT 0,
                        updated_at TEXT NOT NULL
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS reliability_history (
                        id TEXT PRIMARY KEY,
                        source_key TEXT NOT NULL,
                        old_score REAL NOT NULL,
                        new_score REAL NOT NULL,
                        outcome TEXT NOT NULL,
                        reason TEXT NOT NULL,
                        timestamp TEXT NOT NULL
                    )
                    """
                )
                cur.execute(f"PRAGMA user_version = {CURRENT_SCHEMA_VERSION}")
                self.conn.commit()

    def reset(self, preserve_constraints: bool = True, preserve_reliability: bool = False) -> None:
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("DELETE FROM memories")
            cur.execute("DELETE FROM edges")
            cur.execute("DELETE FROM decision_log")
            cur.execute("DELETE FROM entity_aliases")
            cur.execute("DELETE FROM review_items")
            cur.execute("DELETE FROM constraint_alerts")
            cur.execute("DELETE FROM connector_runs")
            cur.execute("DELETE FROM epoch_summaries")
            if not preserve_constraints:
                cur.execute("DELETE FROM constraints")
            if not preserve_reliability:
                cur.execute("DELETE FROM source_reliability_stats")
                cur.execute("DELETE FROM reliability_history")
            self.conn.commit()
            self.graph.clear()

    def close(self) -> None:
        with self._lock:
            self.conn.close()

    def _row_to_memory(self, row: sqlite3.Row) -> MemoryNode:
        keys = set(row.keys())
        dep_keys = json.loads(row["dependency_keys"]) if "dependency_keys" in keys else []
        review_state = row["review_state"] if "review_state" in keys else (
            "needs_review" if bool(row["needs_review"]) else "none"
        )
        consolidated_into = row["consolidated_into"] if "consolidated_into" in keys else None
        return MemoryNode(
            id=row["id"],
            subject=row["subject"],
            attribute=row["attribute"],
            value=row["value"],
            context=row["context"],
            valid_from=row["valid_from"],
            valid_to=row["valid_to"],
            source=row["source"],
            source_reliability=float(row["source_reliability"]),
            confidence=float(row["confidence"]),
            status=row["status"],
            depends_on=json.loads(row["depends_on"]),
            corroborating_sources=json.loads(row["corroborating_sources"]),
            needs_review=bool(row["needs_review"]),
            review_reason=row["review_reason"],
            raw_text=row["raw_text"],
            message_id=row["message_id"],
            created_at=row["created_at"],
            dependency_keys=dep_keys,
            review_state=review_state,
            consolidated_into=consolidated_into,
        )

    def add_memory(self, node: MemoryNode) -> None:
        if node.status not in VALID_STATUSES:
            raise ValueError(f"Invalid status: {node.status}")
        if node.review_state not in VALID_REVIEW_STATES:
            raise ValueError(f"Invalid review_state: {node.review_state}")
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                INSERT OR REPLACE INTO memories (
                    id, subject, attribute, value, context, valid_from, valid_to,
                    source, source_reliability, confidence, status, depends_on,
                    corroborating_sources, needs_review, review_reason, raw_text,
                    message_id, created_at, dependency_keys, review_state, consolidated_into
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    node.id,
                    node.subject,
                    node.attribute,
                    node.value,
                    node.context,
                    node.valid_from,
                    node.valid_to,
                    node.source,
                    node.source_reliability,
                    node.confidence,
                    node.status,
                    json.dumps(node.depends_on),
                    json.dumps(node.corroborating_sources),
                    int(node.needs_review),
                    node.review_reason,
                    node.raw_text,
                    node.message_id,
                    node.created_at,
                    json.dumps(node.dependency_keys),
                    node.review_state,
                    node.consolidated_into,
                ),
            )
            self.conn.commit()
            self._sync_node_to_graph(node)

    def update_memory(self, node: MemoryNode) -> None:
        self.add_memory(node)

    def get_memory(self, memory_id: str) -> Optional[MemoryNode]:
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT * FROM memories WHERE id = ?", (memory_id,))
            row = cur.fetchone()
            return self._row_to_memory(row) if row else None

    def list_memories(
        self,
        statuses: Optional[list[str]] = None,
        subject: Optional[str] = None,
        attribute: Optional[str] = None,
    ) -> list[MemoryNode]:
        query = "SELECT * FROM memories WHERE 1=1"
        params: list[Any] = []
        if statuses:
            placeholders = ",".join("?" for _ in statuses)
            query += f" AND status IN ({placeholders})"
            params.extend(statuses)
        if subject is not None:
            query += " AND subject = ?"
            params.append(subject)
        if attribute is not None:
            query += " AND attribute = ?"
            params.append(attribute)
        query += " ORDER BY valid_from ASC, created_at ASC"
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(query, params)
            return [self._row_to_memory(r) for r in cur.fetchall()]

    def find_candidates(self, subject: str, attribute: str) -> list[MemoryNode]:
        """Step 3: fetch existing memories on the same subject + attribute (non-rejected)."""
        return self.list_memories(
            statuses=["current", "disputed", "historical"],
            subject=subject,
            attribute=attribute,
        )

    def add_edge(
        self,
        source_id: str,
        target_id: str,
        edge_type: str,
        reason: str = "",
        created_at: Optional[str] = None,
    ) -> Optional[str]:
        with self._lock:
            ts = created_at or datetime.utcnow().isoformat()
            if edge_type == "depends_on" and would_create_cycle(self.graph, source_id, target_id):
                rec = DecisionRecord(
                    id=new_id("dec"),
                    timestamp=ts,
                    message_id="",
                    source="graph_guard",
                    claim_summary=f"{source_id} -> {target_id} [depends_on]",
                    relation="cycle",
                    decision="CYCLE_REJECTED",
                    target_memory_id=target_id,
                    new_memory_id=source_id,
                    explanation=(
                        f"CYCLE_REJECTED: Adding depends_on edge {source_id} -> {target_id} "
                        f"would create a dependency cycle; edge skipped."
                    ),
                    flagged_dependents=[],
                )
                self.add_decision(rec)
                return None

            edge_id = new_id("edge")
            cur = self.conn.cursor()
            cur.execute(
                """
                INSERT INTO edges (id, source_id, target_id, edge_type, reason, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (edge_id, source_id, target_id, edge_type, reason, ts),
            )
            self.conn.commit()
            self.graph.add_edge(
                source_id,
                target_id,
                key=edge_id,
                edge_type=edge_type,
                reason=reason,
                created_at=ts,
            )
            return edge_id

    def list_edges(self) -> list[dict[str, Any]]:
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT * FROM edges ORDER BY created_at ASC")
            return [dict(r) for r in cur.fetchall()]

    def remove_edges(self, source_id: str, edge_type: Optional[str] = None) -> int:
        with self._lock:
            cur = self.conn.cursor()
            if edge_type is not None:
                cur.execute(
                    "DELETE FROM edges WHERE source_id = ? AND edge_type = ?",
                    (source_id, edge_type),
                )
            else:
                cur.execute("DELETE FROM edges WHERE source_id = ?", (source_id,))
            removed = cur.rowcount
            self.conn.commit()
            if removed:
                self.rebuild_graph()
            return removed

    def add_decision(self, record: DecisionRecord) -> None:
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                INSERT INTO decision_log (
                    id, timestamp, message_id, source, claim_summary, relation,
                    decision, target_memory_id, new_memory_id, explanation, flagged_dependents
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.id,
                    record.timestamp,
                    record.message_id,
                    record.source,
                    record.claim_summary,
                    record.relation,
                    record.decision,
                    record.target_memory_id,
                    record.new_memory_id,
                    record.explanation,
                    json.dumps(record.flagged_dependents),
                ),
            )
            self.conn.commit()

    def list_decisions(self) -> list[DecisionRecord]:
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT * FROM decision_log ORDER BY timestamp ASC, rowid ASC")
            rows = cur.fetchall()
            return [
                DecisionRecord(
                    id=r["id"],
                    timestamp=r["timestamp"],
                    message_id=r["message_id"],
                    source=r["source"],
                    claim_summary=r["claim_summary"],
                    relation=r["relation"],
                    decision=r["decision"],
                    target_memory_id=r["target_memory_id"],
                    new_memory_id=r["new_memory_id"],
                    explanation=r["explanation"],
                    flagged_dependents=json.loads(r["flagged_dependents"]),
                )
                for r in rows
            ]

    def add_review_item(self, item: ReviewItem) -> None:
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                INSERT OR REPLACE INTO review_items (
                    id, item_type, node_ids, status, created_at,
                    resolved_at, reviewer, note, summary
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item.id,
                    item.item_type,
                    json.dumps(item.node_ids),
                    item.status,
                    item.created_at,
                    item.resolved_at,
                    item.reviewer,
                    item.note,
                    item.summary,
                ),
            )
            self.conn.commit()

    def get_review_item(self, item_id: str) -> Optional[ReviewItem]:
        with self._lock:
            row = self.conn.execute("SELECT * FROM review_items WHERE id = ?", (item_id,)).fetchone()
            if not row:
                return None
            return ReviewItem(
                id=row["id"],
                item_type=row["item_type"],
                node_ids=json.loads(row["node_ids"]),
                status=row["status"],
                created_at=row["created_at"],
                resolved_at=row["resolved_at"],
                reviewer=row["reviewer"],
                note=row["note"],
                summary=row["summary"],
            )

    def list_review_items(self, status: Optional[str] = "open") -> list[ReviewItem]:
        query = "SELECT * FROM review_items WHERE 1=1"
        params: list[Any] = []
        if status is not None:
            query += " AND status = ?"
            params.append(status)
        query += " ORDER BY created_at DESC"
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(query, params)
            rows = cur.fetchall()
            return [
                ReviewItem(
                    id=r["id"],
                    item_type=r["item_type"],
                    node_ids=json.loads(r["node_ids"]),
                    status=r["status"],
                    created_at=r["created_at"],
                    resolved_at=r["resolved_at"],
                    reviewer=r["reviewer"],
                    note=r["note"],
                    summary=r["summary"],
                )
                for r in rows
            ]

    def register_alias(self, alias: str, canonical: str, kind: str) -> None:
        with self._lock:
            cur = self.conn.cursor()
            cur.execute(
                "INSERT OR REPLACE INTO entity_aliases (alias, canonical, kind) VALUES (?, ?, ?)",
                (alias.lower(), canonical, kind),
            )
            self.conn.commit()

    def get_aliases(self, kind: str) -> dict[str, str]:
        with self._lock:
            cur = self.conn.cursor()
            cur.execute("SELECT alias, canonical FROM entity_aliases WHERE kind = ?", (kind,))
            return {r["alias"]: r["canonical"] for r in cur.fetchall()}

    def has_connector_run(self, payload_hash: str) -> bool:
        with self._lock:
            row = self.conn.execute(
                "SELECT 1 FROM connector_runs WHERE payload_hash = ? LIMIT 1",
                (payload_hash,),
            ).fetchone()
            return row is not None

    def record_connector_run(
        self,
        connector_name: str,
        source_ref: str,
        payload_hash: str,
        items_ingested: int,
        timestamp: Optional[str] = None,
    ) -> str:
        run_id = new_id("crun")
        ts = timestamp or datetime.utcnow().replace(microsecond=0).isoformat()
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO connector_runs (id, connector_name, source_ref, payload_hash, items_ingested, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (run_id, connector_name, source_ref, payload_hash, items_ingested, ts),
            )
            self.conn.commit()
        return run_id

    def _sync_node_to_graph(self, node: MemoryNode) -> None:
        self.graph.add_node(
            node.id,
            subject=node.subject,
            attribute=node.attribute,
            value=node.value,
            context=node.context,
            status=node.status,
            confidence=node.confidence,
            valid_from=node.valid_from,
            valid_to=node.valid_to,
            source=node.source,
            needs_review=node.needs_review,
            review_state=node.review_state,
        )

    def rebuild_graph(self) -> None:
        with self._lock:
            self.graph.clear()
            for node in self.list_memories():
                self._sync_node_to_graph(node)
            for edge in self.list_edges():
                self.graph.add_edge(
                    edge["source_id"],
                    edge["target_id"],
                    key=edge["id"],
                    edge_type=edge["edge_type"],
                    reason=edge["reason"],
                    created_at=edge["created_at"],
                )

    def get_dependent_memories(self, memory_id: str) -> list[str]:
        """Iterative BFS with visited set to find direct/transitive dependents without looping."""
        with self._lock:
            dependents: list[str] = []
            visited = {memory_id}
            queue = [memory_id]
            while queue:
                curr = queue.pop(0)
                for u, _, data in self.graph.in_edges(curr, data=True):
                    if data.get("edge_type") == "depends_on" and u not in visited:
                        visited.add(u)
                        dependents.append(u)
                        queue.append(u)
            return dependents
