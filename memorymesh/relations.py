"""Day 2: Hybrid rules + hosted Gemini/Groq NLI relation classifier."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from memorymesh.canonicalizer import canonicalize_value
from memorymesh.config import (
    DEFAULT_SOURCE_RELIABILITY,
    ENABLE_CANONICALIZER,
    SOURCE_RELIABILITY,
)
from memorymesh.llm_router import FreeLLMRouter
from memorymesh.schema import ExtractedClaim, MemoryNode, parse_iso

# Labels: same | update | contradiction | refinement | unrelated


@dataclass
class RelationResult:
    relation: str
    detail: str
    nli_scores: Optional[dict[str, float]] = None


class RelationClassifier:
    """Step 4: Classify relationship between an incoming claim and a candidate memory."""

    def __init__(
        self,
        enable_nli: bool = True,
        enable_canonicalizer: bool = ENABLE_CANONICALIZER,
    ):
        self.enable_nli = enable_nli
        self.enable_canonicalizer = enable_canonicalizer
        self._nli = None  # Compatibility marker; no local NLI model is loaded.
        self.router = FreeLLMRouter()

    def predict_nli(self, premise: str, hypothesis: str) -> Optional[dict[str, float]]:
        if not self.enable_nli:
            return None
        prompt = (
            "Classify whether the hypothesis is entailed by, contradicts, or is neutral to the premise. "
            "Return ONLY JSON: {\"entailment\": number, \"contradiction\": number, \"neutral\": number}; values sum to 1.\n"
            f"Premise: {premise}\nHypothesis: {hypothesis}"
        )
        result = self.router.complete_json(prompt, task="nli")
        data = result.get("data") if result.get("ok") else None
        if not isinstance(data, dict):
            return None
        try:
            return {key: max(0.0, min(1.0, float(data.get(key, 0.0)))) for key in ("entailment", "contradiction", "neutral")}
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _norm_val(val: str) -> str:
        return re.sub(r"\s+", " ", val.strip().lower())

    @staticmethod
    def _is_refinement_text(old_val: str, new_val: str) -> bool:
        """Check if new_val strictly adds qualifying detail onto old_val."""
        o = re.sub(r"\s+", " ", old_val.strip().lower())
        n = re.sub(r"\s+", " ", new_val.strip().lower())
        if o == n:
            return False
        # e.g. "Python 3.12" -> "Python 3.12 on Ubuntu 24.04"
        if o in n and len(n) > len(o) + 2:
            # Make sure it's not a negation or different number suffix like "3.1" in "3.12"
            pattern = r"(?<!\d)" + re.escape(o) + r"(?!\d|\.\d)"
            if re.search(pattern, n):
                return True
        return False

    def classify(
        self,
        claim: ExtractedClaim,
        candidate: MemoryNode,
        claim_source: str,
    ) -> RelationResult:
        # 1. Context mismatch -> unrelated scope (handled as COEXIST in Step 5)
        if claim.context != candidate.context:
            return RelationResult(
                relation="unrelated",
                detail=f"different_context ({claim.context} vs {candidate.context})",
            )

        old_v = self._norm_val(candidate.value)
        new_v = self._norm_val(claim.value)

        # 2. Exact or canonicalized match (e.g. '15 minutes' == '900 seconds', '3.12' == 'v3.12.0')
        if old_v == new_v:
            return RelationResult(relation="same", detail="exact_value_match")
        if self.enable_canonicalizer:
            if canonicalize_value(candidate.value) == canonicalize_value(claim.value):
                return RelationResult(relation="same", detail="canonical_value_match")

        # 3. Deterministic refinement check (adds detail without changing core value)
        if self._is_refinement_text(candidate.value, claim.value):
            premise = f"{candidate.subject} {candidate.attribute.replace('_', ' ')} is {candidate.value}."
            hypothesis = f"{claim.subject} {claim.attribute.replace('_', ' ')} is {claim.value}."
            nli = self.predict_nli(premise, hypothesis)
            if nli is None or nli["contradiction"] < 0.70:
                return RelationResult(
                    relation="refinement",
                    detail="adds_detail_to_existing_fact",
                    nli_scores=nli,
                )

        # 4. Deterministic rules for same attribute + clearly different structured value
        # Avoids NLI pitfalls on version strings/numbers/owners
        claim_dt = parse_iso(claim.time)
        cand_dt = parse_iso(candidate.valid_from)
        claim_rel = SOURCE_RELIABILITY.get(claim_source, DEFAULT_SOURCE_RELIABILITY)
        cand_rel = candidate.source_reliability

        # If numeric/version/identifier clearly changed:
        has_digits_old = bool(re.search(r"\d", old_v))
        has_digits_new = bool(re.search(r"\d", new_v))
        if has_digits_old and has_digits_new:
            if claim_dt > cand_dt and claim_rel >= cand_rel - 0.05:
                return RelationResult(
                    relation="update",
                    detail="rule_newer_version_or_numeric_value",
                )
            return RelationResult(
                relation="contradiction",
                detail="rule_conflicting_version_or_numeric_value",
            )

        # 5. Ambiguous non-numeric text: invoke local NLI cross-encoder
        premise = f"{candidate.subject} {candidate.attribute.replace('_', ' ')} is {candidate.value}."
        hypothesis = f"{claim.subject} {claim.attribute.replace('_', ' ')} is {claim.value}."
        nli = self.predict_nli(premise, hypothesis)

        if nli is not None:
            if nli["entailment"] >= 0.75:
                if len(new_v) > len(old_v) + 3:
                    return RelationResult(relation="refinement", detail="nli_entailment_refinement", nli_scores=nli)
                return RelationResult(relation="same", detail="nli_entailment_same", nli_scores=nli)
            if nli["contradiction"] >= 0.55:
                if claim_dt > cand_dt and claim_rel >= cand_rel:
                    return RelationResult(relation="update", detail="nli_contradiction_newer_supersedes", nli_scores=nli)
                return RelationResult(relation="contradiction", detail="nli_contradiction", nli_scores=nli)

        # 6. Fallback rule for different categorical values (e.g., two different owners)
        if claim_dt > cand_dt and claim_rel >= cand_rel:
            return RelationResult(relation="update", detail="rule_newer_value_supersedes", nli_scores=nli)
        return RelationResult(relation="contradiction", detail="rule_conflicting_value", nli_scores=nli)
