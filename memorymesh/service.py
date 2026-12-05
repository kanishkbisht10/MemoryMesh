"""Single service entry point shared by Streamlit UI, FastAPI REST, MCP server, and connectors."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from memorymesh.answering import AnswerSynthesizer, SynthesizedAnswer
from memorymesh.baseline import BaselineDoc, NaiveRAGBaseline
from memorymesh.config import (
    CACHE_PATH,
    CONSOLIDATION_MIN_AGE_DAYS,
    CONSOLIDATION_MIN_CHAIN,
    CONSTRAINTS_PATH,
    DB_PATH,
    ENABLE_CANONICALIZER,
    ENABLE_CONSENSUS,
    ENABLE_MULTI_CLAIM,
    ENABLE_PER_ATTRIBUTE_POLICY,
    ENABLE_RELIABILITY_LEARNING,
    ENTITY_GUARD,
    EVAL_RESULTS_PATH,
    QUESTIONS_PATH,
    RETRIEVAL_MODE,
    get_runtime_settings,
)
from memorymesh.consolidation import ConsolidationEngine
from memorymesh.constraints import ConstraintAlert, ConstraintEngine, ConstraintRule
from memorymesh.diffing import DiffEngine
from memorymesh.evaluator import run_benchmark
from memorymesh.pipeline import MemoryMeshPipeline
from memorymesh.retriever import MemoryRetriever, RetrievedMemory
from memorymesh.review import ReviewQueueManager
from memorymesh.schema import DecisionRecord, MemoryNode, MemoryStore, ReviewItem


class MemoryService:
    """Unified facade over MemoryMeshPipeline, MemoryRetriever, and MemoryStore."""

    def __init__(
        self,
        db_path: Path | str | None = None,
        cache_path: Path | str | None = None,
        enable_nli: Optional[bool] = None,
        use_live_api: bool = True,
        retrieval_mode: Optional[str] = None,
        entity_guard: str = ENTITY_GUARD,
        enable_multi_claim: bool = ENABLE_MULTI_CLAIM,
        enable_canonicalizer: bool = ENABLE_CANONICALIZER,
        enable_per_attribute_policy: bool = ENABLE_PER_ATTRIBUTE_POLICY,
        enable_consensus: bool = ENABLE_CONSENSUS,
        enable_reliability_learning: bool = ENABLE_RELIABILITY_LEARNING,
    ):
        cfg = get_runtime_settings()
        resolved_db = Path(db_path) if db_path is not None else cfg["db_path"]
        resolved_cache = Path(cache_path) if cache_path is not None else cfg["cache_path"]
        resolved_nli = (not cfg["lite_mode"] and not cfg["no_ml_mode"]) if enable_nli is None else enable_nli
        resolved_mode = (
            ("bm25" if cfg["no_ml_mode"] else "hybrid" if cfg["lite_mode"] else RETRIEVAL_MODE)
            if retrieval_mode is None
            else retrieval_mode
        )
        self.lite_mode = cfg["lite_mode"]
        self.pipeline = MemoryMeshPipeline(
            db_path=resolved_db,
            cache_path=resolved_cache,
            enable_nli=resolved_nli,
            use_live_api=use_live_api,
            entity_guard=entity_guard,
            enable_multi_claim=enable_multi_claim,
            enable_canonicalizer=enable_canonicalizer,
            enable_per_attribute_policy=enable_per_attribute_policy,
            enable_consensus=enable_consensus,
            enable_reliability_learning=enable_reliability_learning,
            enable_embeddings=not cfg["no_ml_mode"],
        )
        self.store: MemoryStore = self.pipeline.store
        self.reliability_learner = self.pipeline.reliability_learner
        self.retriever = MemoryRetriever(
            self.store,
            self.pipeline.normalizer,
            retrieval_mode=resolved_mode,
        )
        self.baseline = NaiveRAGBaseline(self.pipeline.normalizer)
        self.review_manager = ReviewQueueManager(
            self.store,
            reliability_learner=self.reliability_learner,
            enable_reliability_learning=enable_reliability_learning,
        )
        self.diff_engine = DiffEngine(self.store)
        self.constraint_engine = ConstraintEngine(self.store)
        self.consolidation_engine = ConsolidationEngine(self.store)
        self.answer_synthesizer = AnswerSynthesizer(self.retriever, cache_path=cache_path)

    def ingest_message(
        self,
        text: str,
        source: str,
        timestamp: str,
        message_id: str = "",
        reference_time: Optional[str] = None,
        context_hint: Optional[str] = None,
    ) -> list[DecisionRecord]:
        return self.pipeline.ingest_message(
            text=text,
            source=source,
            timestamp=timestamp,
            message_id=message_id,
            reference_time=reference_time,
            context_hint=context_hint,
        )

    def ingest_claims(
        self,
        raw_claims: list[dict[str, Any]],
        source: str,
        timestamp: str,
        message_id: str = "",
        context_hint: Optional[str] = None,
        reference_time: Optional[str] = None,
        raw_text: str = "",
    ) -> list[DecisionRecord]:
        return self.pipeline.ingest_claims(
            raw_claims=raw_claims,
            source=source,
            timestamp=timestamp,
            message_id=message_id,
            context_hint=context_hint,
            reference_time=reference_time,
            raw_text=raw_text,
        )

    def ingest_connector_items(self, items: list[Any]) -> list[DecisionRecord]:
        records: list[DecisionRecord] = []
        for item in items:
            ts = item.timestamp.isoformat() if hasattr(item.timestamp, "isoformat") else str(item.timestamp)
            if item.claims:
                recs = self.ingest_claims(
                    raw_claims=item.claims,
                    source=item.source,
                    timestamp=ts,
                    message_id=item.source_ref,
                    context_hint=item.context_hint,
                    reference_time=ts,
                    raw_text=item.text or "",
                )
            elif item.text:
                recs = self.ingest_message(
                    text=item.text,
                    source=item.source,
                    timestamp=ts,
                    message_id=item.source_ref,
                    reference_time=ts,
                    context_hint=item.context_hint,
                )
            else:
                recs = []
            records.extend(recs)
        return records

    def ingest_scenario(
        self,
        messages: list[dict[str, Any]],
        reset: bool = True,
        reference_time: Optional[str] = None,
    ) -> list[DecisionRecord]:
        return self.pipeline.ingest_scenario(
            messages=messages,
            reset=reset,
            reference_time=reference_time,
        )

    def retrieve(
        self,
        query: str,
        as_of: Optional[str] = None,
        context: Optional[str] = None,
        top_k: int = 5,
        include_disputed: bool = True,
    ) -> list[RetrievedMemory]:
        return self.retriever.retrieve(
            query=query,
            as_of=as_of,
            context=context,
            top_k=top_k,
            include_disputed=include_disputed,
        )

    def baseline_retrieve(
        self,
        messages: list[dict[str, Any]],
        query: str,
        top_k: int = 3,
    ) -> list[tuple[BaselineDoc, float]]:
        self.baseline.index_messages(messages)
        return self.baseline.retrieve(query, top_k=top_k)

    def list_memories(
        self,
        statuses: Optional[list[str]] = None,
        subject: Optional[str] = None,
        attribute: Optional[str] = None,
    ) -> list[MemoryNode]:
        return self.store.list_memories(statuses=statuses, subject=subject, attribute=attribute)

    def get_memory(self, memory_id: str) -> Optional[MemoryNode]:
        return self.store.get_memory(memory_id)

    def list_decisions(self) -> list[DecisionRecord]:
        return self.store.list_decisions()

    def list_edges(self) -> list[dict[str, Any]]:
        return self.store.list_edges()

    def get_schema_version(self) -> int:
        return self.store.get_schema_version()

    def list_review_items(self, status: Optional[str] = "open") -> list[ReviewItem]:
        return self.review_manager.list_review_items(status=status)

    def resolve_dispute(
        self,
        item_id: str,
        winner_node_id: str,
        reviewer: str,
        note: str,
        decision_time: Optional[str] = None,
    ) -> DecisionRecord:
        return self.review_manager.resolve_dispute(
            item_id=item_id,
            winner_node_id=winner_node_id,
            reviewer=reviewer,
            note=note,
            decision_time=decision_time,
        )

    def verify_node(
        self,
        node_id: str,
        reviewer: str,
        note: str,
        decision_time: Optional[str] = None,
    ) -> DecisionRecord:
        return self.review_manager.verify_node(
            node_id=node_id,
            reviewer=reviewer,
            note=note,
            decision_time=decision_time,
        )

    def reanchor_dependency(
        self,
        node_id: str,
        new_upstream_id: str,
        reviewer: str,
        note: str,
        decision_time: Optional[str] = None,
    ) -> DecisionRecord:
        return self.review_manager.reanchor_dependency(
            node_id=node_id,
            new_upstream_id=new_upstream_id,
            reviewer=reviewer,
            note=note,
            decision_time=decision_time,
        )

    def diff_between(
        self,
        date_a: str,
        date_b: str,
        filters: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        return self.diff_engine.diff_between(date_a=date_a, date_b=date_b, filters=filters)

    def add_constraint(self, rule: ConstraintRule | dict[str, Any]) -> ConstraintRule:
        return self.constraint_engine.add_constraint(rule)

    def toggle_constraint(self, constraint_id: str, enabled: bool) -> None:
        self.constraint_engine.toggle_constraint(constraint_id, enabled)

    def load_constraints(self, path: Path | str = CONSTRAINTS_PATH) -> list[ConstraintRule]:
        return self.constraint_engine.load_rules_from_file(path)

    def list_constraints(self, enabled_only: bool = False) -> list[ConstraintRule]:
        return self.constraint_engine.list_constraints(enabled_only=enabled_only)

    def list_constraint_alerts(self, status: Optional[str] = "open") -> list[ConstraintAlert]:
        return self.constraint_engine.list_alerts(status=status)

    def get_review_alerts(self) -> dict[str, Any]:
        return {
            "review_items": [i.to_dict() for i in self.list_review_items(status="open")],
            "constraint_alerts": [a.to_dict() for a in self.list_constraint_alerts(status="open")],
        }

    def consolidate(
        self,
        dry_run: bool = True,
        reference_time: Optional[str] = None,
        min_chain: int = CONSOLIDATION_MIN_CHAIN,
        min_age_days: int = CONSOLIDATION_MIN_AGE_DAYS,
    ) -> dict[str, Any]:
        return self.consolidation_engine.consolidate(
            dry_run=dry_run,
            reference_time=reference_time,
            min_chain=min_chain,
            min_age_days=min_age_days,
        )

    def list_epoch_summaries(self) -> list[dict[str, Any]]:
        return self.consolidation_engine.list_epoch_summaries()

    def get_graph_health(self) -> dict[str, Any]:
        return self.consolidation_engine.get_graph_health()

    def get_source_reliabilities(self) -> list[dict[str, Any]]:
        return self.reliability_learner.list_stats()

    def get_reliability_history(self) -> list[dict[str, Any]]:
        return self.reliability_learner.list_history()

    def record_source_outcome(
        self,
        source_key: str,
        won: bool,
        reason: str,
        timestamp: Optional[str] = None,
    ) -> dict[str, Any]:
        return self.reliability_learner.record_outcome(
            source_key=source_key,
            won=won,
            reason=reason,
            timestamp=timestamp,
        )

    def reset_reliability_stats(self) -> None:
        self.reliability_learner.reset()

    def answer_question(
        self,
        question: str,
        as_of: Optional[str] = None,
        context: Optional[str] = None,
        top_k: int = 5,
        use_llm_polish: bool = False,
    ) -> SynthesizedAnswer:
        return self.answer_synthesizer.answer(
            question=question,
            as_of=as_of,
            context=context,
            top_k=top_k,
            use_llm_polish=use_llm_polish,
        )

    def run_benchmark(
        self,
        messages: list[dict[str, Any]],
        questions_path: Path | str = QUESTIONS_PATH,
        save_path: Path | str | None = EVAL_RESULTS_PATH,
    ) -> dict[str, Any]:
        return run_benchmark(
            pipeline=self.pipeline,
            messages=messages,
            questions_path=questions_path,
            save_path=save_path,
        )

    def close(self) -> None:
        self.pipeline.close()
