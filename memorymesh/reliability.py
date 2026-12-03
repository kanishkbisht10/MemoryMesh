"""Phase 6: Guarded Bayesian Beta(alpha, beta) source reliability learning."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from memorymesh.config import DEFAULT_SOURCE_RELIABILITY, SOURCE_RELIABILITY
from memorymesh.schema import DecisionRecord, MemoryStore, new_id


class SourceReliabilityLearner:
    """Maintains Beta(alpha, beta) source reliability posteriors with cold-start & delta guards."""

    def __init__(
        self,
        store: MemoryStore,
        min_updates_before_shift: int = 3,
        max_delta_per_update: float = 0.08,
        prior_strength: float = 10.0,
    ):
        self.store = store
        self.min_updates_before_shift = max(1, min_updates_before_shift)
        self.max_delta_per_update = max(0.01, max_delta_per_update)
        self.prior_strength = max(2.0, prior_strength)

    @staticmethod
    def static_prior(source_key: str) -> float:
        return float(SOURCE_RELIABILITY.get(source_key, DEFAULT_SOURCE_RELIABILITY))

    def _ensure_source_row(self, source_key: str, ts: Optional[str] = None) -> dict[str, Any]:
        prior = self.static_prior(source_key)
        p_alpha = max(0.5, min(self.prior_strength - 0.5, prior * self.prior_strength))
        p_beta = max(0.5, self.prior_strength - p_alpha)
        now = ts or datetime.utcnow().replace(microsecond=0).isoformat()
        with self.store._lock:
            row = self.store.conn.execute(
                "SELECT * FROM source_reliability_stats WHERE source_key = ?",
                (source_key,),
            ).fetchone()
            if row is not None:
                return dict(row)
            self.store.conn.execute(
                """
                INSERT INTO source_reliability_stats (
                    source_key, alpha, beta, prior_alpha, prior_beta,
                    effective_score, updates_count, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (source_key, p_alpha, p_beta, p_alpha, p_beta, round(prior, 4), now),
            )
            self.store.conn.commit()
        return {
            "source_key": source_key,
            "alpha": p_alpha,
            "beta": p_beta,
            "prior_alpha": p_alpha,
            "prior_beta": p_beta,
            "effective_score": round(prior, 4),
            "updates_count": 0,
            "updated_at": now,
        }

    def get_reliability(self, source_key: str, enabled: bool = True) -> float:
        if not enabled:
            return self.static_prior(source_key)
        with self.store._lock:
            row = self.store.conn.execute(
                "SELECT effective_score, updates_count FROM source_reliability_stats WHERE source_key = ?",
                (source_key,),
            ).fetchone()
        if row is None or int(row["updates_count"]) < self.min_updates_before_shift:
            return self.static_prior(source_key)
        return float(row["effective_score"])

    def record_outcome(
        self,
        source_key: str,
        won: bool,
        reason: str,
        timestamp: Optional[str] = None,
        weight: float = 1.0,
        log_decision: bool = True,
    ) -> dict[str, Any]:
        ts = timestamp or datetime.utcnow().replace(microsecond=0).isoformat()
        row = self._ensure_source_row(source_key, ts=ts)

        old_eff = float(row["effective_score"])
        alpha = float(row["alpha"]) + (max(0.1, weight) if won else 0.0)
        beta = float(row["beta"]) + (0.0 if won else max(0.1, weight))
        updates_count = int(row["updates_count"]) + 1
        posterior = alpha / (alpha + beta)

        if updates_count < self.min_updates_before_shift:
            new_eff = old_eff
        else:
            step = max(-self.max_delta_per_update, min(self.max_delta_per_update, posterior - old_eff))
            new_eff = round(max(0.05, min(0.99, old_eff + step)), 4)

        with self.store._lock:
            self.store.conn.execute(
                """
                UPDATE source_reliability_stats
                SET alpha = ?, beta = ?, effective_score = ?, updates_count = ?, updated_at = ?
                WHERE source_key = ?
                """,
                (alpha, beta, new_eff, updates_count, ts, source_key),
            )
            self.store.conn.execute(
                """
                INSERT INTO reliability_history (
                    id, source_key, old_score, new_score, outcome, reason, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_id("rel"),
                    source_key,
                    old_eff,
                    new_eff,
                    "win" if won else "loss",
                    reason,
                    ts,
                ),
            )
            self.store.conn.commit()

        if log_decision:
            rec = DecisionRecord(
                id=new_id("dec"),
                timestamp=ts,
                message_id="reliability",
                source=source_key,
                claim_summary=f"source_reliability({source_key})",
                relation="confirmation" if won else "contradiction",
                decision="RELIABILITY_UPDATE",
                target_memory_id=None,
                new_memory_id=None,
                explanation=(
                    f"RELIABILITY_UPDATE ({'win' if won else 'loss'}) for '{source_key}': "
                    f"{old_eff:.4f} -> {new_eff:.4f} (updates={updates_count}, posterior={posterior:.4f}). "
                    f"Reason: {reason}"
                ),
                flagged_dependents=[],
            )
            self.store.add_decision(rec)

        return {
            "source_key": source_key,
            "old_score": old_eff,
            "new_score": new_eff,
            "posterior": round(posterior, 4),
            "updates_count": updates_count,
            "won": won,
        }

    def record_adjudication(
        self,
        winner_sources: list[str],
        loser_sources: list[str],
        reason: str,
        timestamp: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        seen_win = set(winner_sources)
        for src in dict.fromkeys(winner_sources):
            results.append(self.record_outcome(src, won=True, reason=reason, timestamp=timestamp))
        for src in dict.fromkeys(loser_sources):
            if src not in seen_win:
                results.append(self.record_outcome(src, won=False, reason=reason, timestamp=timestamp))
        return results

    def list_stats(self) -> list[dict[str, Any]]:
        # Ensure all known static sources are represented cleanly
        for src in SOURCE_RELIABILITY:
            self._ensure_source_row(src)
        with self.store._lock:
            rows = self.store.conn.execute(
                "SELECT * FROM source_reliability_stats ORDER BY effective_score DESC, source_key ASC"
            ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            alpha = float(d["alpha"])
            beta = float(d["beta"])
            prior_alpha = float(d["prior_alpha"])
            prior_beta = float(d["prior_beta"])
            d["prior_score"] = round(prior_alpha / (prior_alpha + prior_beta), 4)
            d["posterior_score"] = round(alpha / (alpha + beta), 4)
            out.append(d)
        return out

    def list_history(self) -> list[dict[str, Any]]:
        with self.store._lock:
            rows = self.store.conn.execute(
                "SELECT * FROM reliability_history ORDER BY timestamp ASC, rowid ASC"
            ).fetchall()
        return [dict(r) for r in rows]

    def reset(self) -> None:
        with self.store._lock:
            self.store.conn.execute("DELETE FROM source_reliability_stats")
            self.store.conn.execute("DELETE FROM reliability_history")
            self.store.conn.commit()
