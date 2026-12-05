"""End-to-end MemoryMesh ingestion pipeline (Steps 1-6)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from memorymesh.config import (
    CACHE_PATH,
    DB_PATH,
    ENABLE_CANONICALIZER,
    ENABLE_CONSENSUS,
    ENABLE_MULTI_CLAIM,
    ENABLE_PER_ATTRIBUTE_POLICY,
    ENABLE_RELIABILITY_LEARNING,
    ENTITY_GUARD,
)
from memorymesh.decision_engine import DecisionEngine
from memorymesh.extractor import ClaimExtractor
from memorymesh.normalizer import EntityNormalizer
from memorymesh.relations import RelationClassifier
from memorymesh.reliability import SourceReliabilityLearner
from memorymesh.schema import DecisionRecord, ExtractedClaim, MemoryStore, new_id


class MemoryMeshPipeline:
    """Orchestrates Steps 1-6: Extract -> Normalize -> Candidates -> Relate -> Decide -> Update."""

    def __init__(
        self,
        db_path: Path | str = DB_PATH,
        cache_path: Path | str = CACHE_PATH,
        enable_nli: bool = True,
        use_live_api: bool = True,
        entity_guard: str = ENTITY_GUARD,
        enable_multi_claim: bool = ENABLE_MULTI_CLAIM,
        enable_canonicalizer: bool = ENABLE_CANONICALIZER,
        enable_per_attribute_policy: bool = ENABLE_PER_ATTRIBUTE_POLICY,
        enable_consensus: bool = ENABLE_CONSENSUS,
        enable_reliability_learning: bool = ENABLE_RELIABILITY_LEARNING,
        enable_embeddings: bool = True,
    ):
        self.store = MemoryStore(db_path)
        self.reliability_learner = SourceReliabilityLearner(self.store)
        self.extractor = ClaimExtractor(cache_path, enable_multi_claim=enable_multi_claim)
        self.normalizer = EntityNormalizer(
            self.store, entity_guard=entity_guard, enable_embeddings=enable_embeddings
        )
        self.classifier = RelationClassifier(
            enable_nli=enable_nli,
            enable_canonicalizer=enable_canonicalizer,
        )
        self.engine = DecisionEngine(
            self.store,
            self.classifier,
            enable_per_attribute_policy=enable_per_attribute_policy,
            enable_consensus=enable_consensus,
            reliability_learner=self.reliability_learner,
            enable_reliability_learning=enable_reliability_learning,
        )
        self.use_live_api = use_live_api

    def _process_extracted_claims(
        self,
        claims: list[ExtractedClaim],
        source: str,
        message_id: str,
        context_hint: Optional[str] = None,
        reference_time: Optional[str] = None,
    ) -> list[DecisionRecord]:
        records: list[DecisionRecord] = []
        for claim in claims:
            if context_hint and (not claim.context or claim.context == "global"):
                claim.context = context_hint
            claim.subject = self.normalizer.normalize_subject(claim.subject)
            claim.attribute = self.normalizer.normalize_attribute(claim.attribute)
            claim.context = self.normalizer.normalize_context(claim.context)
            normalized_deps: list[str] = []
            for dep in claim.depends_on:
                if ":" in dep:
                    ds, da = dep.split(":", 1)
                    ns = self.normalizer.normalize_subject(ds)
                    na = self.normalizer.normalize_attribute(da)
                    normalized_deps.append(f"{ns}:{na}")
                else:
                    normalized_deps.append(dep)
            claim.depends_on = normalized_deps

            rec = self.engine.process_claim(
                claim=claim,
                source=source,
                message_id=message_id,
                reference_time=reference_time,
            )
            records.append(rec)
        return records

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
        """Accept pre-structured claims (e.g. from Terraform connector) and skip Step 1 extraction."""
        claims = ClaimExtractor.validate_claims(raw_claims, default_time=timestamp, raw_text=raw_text)
        return self._process_extracted_claims(
            claims=claims,
            source=source,
            message_id=message_id,
            context_hint=context_hint,
            reference_time=reference_time,
        )

    def ingest_message(
        self,
        text: str,
        source: str,
        timestamp: str,
        message_id: str = "",
        reference_time: Optional[str] = None,
        context_hint: Optional[str] = None,
    ) -> list[DecisionRecord]:
        claims, _backend = self.extractor.extract(
            text=text,
            timestamp=timestamp,
            message_id=message_id,
            use_live_api=self.use_live_api,
        )
        if not claims:
            rec = DecisionRecord(
                id=new_id("dec"),
                timestamp=timestamp,
                message_id=message_id,
                source=source,
                claim_summary=text.strip()[:80],
                relation="distractor",
                decision="REJECT",
                target_memory_id=None,
                new_memory_id=None,
                explanation="REJECT: No factual engineering claim extracted (chatter/distractor skipped).",
                flagged_dependents=[],
            )
            self.store.add_decision(rec)
            return [rec]
        return self._process_extracted_claims(
            claims=claims,
            source=source,
            message_id=message_id,
            context_hint=context_hint,
            reference_time=reference_time,
        )

    def ingest_scenario(
        self,
        messages: list[dict[str, Any]],
        reset: bool = True,
        reference_time: Optional[str] = None,
    ) -> list[DecisionRecord]:
        if reset:
            self.store.reset()
        all_records: list[DecisionRecord] = []
        ordered = sorted(messages, key=lambda m: (m.get("arrival_order", 0), m["timestamp"]))
        ref = reference_time or max(m["timestamp"] for m in ordered)
        for msg in ordered:
            recs = self.ingest_message(
                text=msg["text"],
                source=msg["source"],
                timestamp=msg["timestamp"],
                message_id=msg.get("id", ""),
                reference_time=ref,
            )
            all_records.extend(recs)
        return all_records

    def close(self) -> None:
        self.store.close()
