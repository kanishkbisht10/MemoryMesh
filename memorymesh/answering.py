"""Phase 5: Answer synthesis with uncertainty, citations, and hallucination guard."""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Optional

import httpx

from memorymesh.config import ABSTENTION_MIN_CONFIDENCE, CACHE_PATH, GEMINI_MODEL
from memorymesh.retriever import MemoryRetriever, RetrievedMemory
from memorymesh.schema import MemoryNode

_STOPWORDS = {
    "what", "which", "who", "when", "where", "how", "is", "are", "was", "were",
    "does", "do", "did", "the", "a", "an", "in", "on", "at", "for", "to", "of",
    "now", "currently", "despite", "running", "use", "uses", "used", "using",
    "have", "has", "many", "still", "settled", "or", "after", "late", "before",
    "ignoring", "model", "tier", "limit", "mode", "version", "policy",
}


@dataclass
class AnswerCitation:
    node_id: str
    subject: str
    attribute: str
    value: str
    context: str
    source: str
    confidence: float
    valid_from: str
    valid_to: Optional[str]
    status: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SynthesizedAnswer:
    question: str
    answer_text: str
    value: str
    status: str  # current | historical | disputed | unknown
    confidence: float
    valid_from: Optional[str]
    valid_to: Optional[str]
    sources: list[str] = field(default_factory=list)
    needs_review: bool = False
    citations: list[AnswerCitation] = field(default_factory=list)
    used_llm_polish: bool = False

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["citations"] = [c.to_dict() for c in self.citations]
        return d


def verify_grounded_output(rendered_text: str, facts: list[MemoryNode], question: str) -> bool:
    """Hallucination guard: ensure rendered text introduces no new numbers/versions/entities absent from inputs."""
    allowed_blob = " ".join(
        [question]
        + [f"{f.subject} {f.attribute} {f.value} {f.context} {f.source} {f.valid_from} {f.valid_to or ''}" for f in facts]
    ).lower()

    # Check every numeric/version token in rendered output
    nums_out = set(re.findall(r"\b\d+(?:\.\d+)*\b", rendered_text.lower()))
    nums_in = set(re.findall(r"\b\d+(?:\.\d+)*\b", allowed_blob))
    if not nums_out.issubset(nums_in):
        return False

    # Check CamelCase / capitalized proper nouns (excluding common English sentence starters)
    common_words = {"the", "current", "historical", "disputed", "unknown", "source", "sources", "valid", "from", "to", "present", "both", "note", "needs", "review", "as", "of", "and", "or", "is", "are", "was", "between"}
    caps_out = set(re.findall(r"\b[A-Z][A-Za-z0-9_-]{2,}\b", rendered_text))
    for tok in caps_out:
        if tok.lower() in common_words:
            continue
        if tok.lower() not in allowed_blob:
            return False
    return True


def _extract_query_entities(question: str) -> list[str]:
    # Strip contrasting clauses ("despite ...", "ignoring ...") so distractor entities aren't treated as the target
    focus_q = re.split(r"\b(?:despite|ignoring)\b", question, maxsplit=1, flags=re.IGNORECASE)[0]
    words = re.findall(r"[A-Za-z0-9_-]+", focus_q)
    entities: list[str] = []
    for idx, w in enumerate(words):
        if idx == 0 and w.lower() in {"what", "which", "who", "when", "where", "how", "is", "does", "did"}:
            continue
        # CamelCase / PascalCase / known infra acronyms (not months or generic words)
        if re.match(r"^[A-Z][a-z]+[A-Z][A-Za-z0-9]*$", w) or re.match(r"^[A-Z][A-Za-z0-9_-]*DB$", w):
            entities.append(w)
    return entities


def _token_stem_overlap(q_tokens: set[str], target_tokens: set[str]) -> bool:
    if q_tokens & target_tokens:
        return True
    aliases = {"owns": "owner", "owned": "owner", "ownership": "owner"}
    mapped_q = {aliases.get(t, t) for t in q_tokens}
    if mapped_q & target_tokens:
        return True
    for qt in mapped_q:
        for tt in target_tokens:
            if len(qt) >= 5 and len(tt) >= 5 and qt[:5] == tt[:5]:
                return True
    return False


def _is_relevant_hit(question: str, hit: RetrievedMemory, explicit_context: Optional[str]) -> bool:
    node = hit.node
    q_lower = question.lower()

    # 1. Explicit context mismatch -> abstain if only global fallback exists and query asks about a specific env
    if explicit_context and node.context != explicit_context:
        if explicit_context in {"dev", "archive", "us-east", "eu-west"} and node.context == "global":
            if f"in {explicit_context}" in q_lower and hit.semantic_score < 0.72:
                return False

    # 2. If query names specific CamelCase entities, require at least one to match node.subject
    q_entities = _extract_query_entities(question)
    if q_entities:
        subj_l = node.subject.lower()
        if not any(ent.lower() in subj_l or subj_l in ent.lower() for ent in q_entities):
            return False

    # 3. Attribute/content overlap check to catch unknown attributes on a known entity
    q_tokens = {t for t in re.findall(r"[a-z0-9]+", q_lower) if len(t) >= 3 and t not in _STOPWORDS}
    subj_tokens = set(re.findall(r"[a-z0-9]+", node.subject.lower()))
    attr_tokens = set(re.findall(r"[a-z0-9]+", node.attribute.lower()))
    val_tokens = set(re.findall(r"[a-z0-9]+", node.value.lower()))
    q_attr_tokens = q_tokens - subj_tokens - {"january", "february", "march", "april", "may", "june", "settled"}

    if q_attr_tokens:
        if not _token_stem_overlap(q_attr_tokens, attr_tokens | val_tokens):
            if hit.semantic_score < 0.76:
                return False

    return True


class AnswerSynthesizer:
    """Synthesizes grounded answers with explicit status, citations, and abstention."""

    def __init__(
        self,
        retriever: MemoryRetriever,
        cache_path: Path | str = CACHE_PATH,
    ):
        self.retriever = retriever
        self.cache_path = Path(cache_path)

    def _build_citation(self, hit: RetrievedMemory) -> AnswerCitation:
        n = hit.node
        return AnswerCitation(
            node_id=n.id,
            subject=n.subject,
            attribute=n.attribute,
            value=n.value,
            context=n.context,
            source=n.source,
            confidence=hit.temporal_confidence,
            valid_from=n.valid_from,
            valid_to=n.valid_to,
            status=n.status,
        )

    def _polish_with_llm(self, question: str, draft: str, facts: list[MemoryNode]) -> tuple[str, bool]:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            return draft, False
        facts_json = json.dumps(
            [
                {
                    "subject": f.subject,
                    "attribute": f.attribute,
                    "value": f.value,
                    "context": f.context,
                    "status": f.status,
                    "source": f.source,
                    "valid_from": f.valid_from,
                    "valid_to": f.valid_to,
                }
                for f in facts
            ]
        )
        prompt = (
            "Rewrite the draft answer into 1-2 clear sentences using ONLY the provided facts. "
            "Do NOT invent any numbers, versions, entities, or sources.\n\n"
            f"Question: {question}\nFacts: {facts_json}\nDraft: {draft}"
        )
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={api_key}"
            resp = httpx.post(
                url,
                json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.0}},
                timeout=15.0,
            )
            resp.raise_for_status()
            rendered = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            if verify_grounded_output(rendered, facts, question):
                return rendered, True
        except Exception:
            pass
        return draft, False

    def answer(
        self,
        question: str,
        as_of: Optional[str] = None,
        context: Optional[str] = None,
        top_k: int = 5,
        use_llm_polish: bool = False,
    ) -> SynthesizedAnswer:
        hits = self.retriever.retrieve(
            query=question,
            as_of=as_of,
            context=context,
            top_k=max(top_k, 15),
            include_disputed=True,
        )
        relevant = [h for h in hits if _is_relevant_hit(question, h, context)]

        # Value-verification fallback (e.g. "Does EdgeProxy use Memcached?"):
        # if a mentioned historical/rejected value maps to an attribute on that entity, return current value for that attribute.
        if not relevant and hits:
            q_lower = question.lower()
            q_entities = _extract_query_entities(question)
            q_vals = {t for t in re.findall(r"[a-z0-9_.-]+", q_lower) if len(t) >= 4 and t not in _STOPWORDS}
            if q_entities and q_vals:
                matched_attrs: set[tuple[str, str]] = set()
                for m in self.retriever.store.list_memories():
                    if any(e.lower() in m.subject.lower() for e in q_entities):
                        m_val_tokens = set(re.findall(r"[a-z0-9_.-]+", m.value.lower()))
                        if q_vals & m_val_tokens:
                            matched_attrs.add((m.subject, m.attribute))
                if matched_attrs:
                    relevant = [h for h in hits if (h.node.subject, h.node.attribute) in matched_attrs]

        if not relevant or (relevant[0].node.status != "disputed" and relevant[0].temporal_confidence < ABSTENTION_MIN_CONFIDENCE):
            return SynthesizedAnswer(
                question=question,
                answer_text="unknown: no verified memory found matching this query and time/context filter.",
                value="unknown",
                status="unknown",
                confidence=0.0,
                valid_from=None,
                valid_to=None,
                sources=[],
                needs_review=False,
                citations=[],
            )

        top = relevant[0]
        # Check for active disputed group on the top subject+attribute+context
        if top.node.status == "disputed":
            disputed_peers = [
                h for h in relevant
                if h.node.status == "disputed"
                and h.node.subject == top.node.subject
                and h.node.attribute == top.node.attribute
                and h.node.context == top.node.context
            ]
            if len(disputed_peers) < 2:
                # Fetch any peer disputed nodes from store matching same key
                for m in self.retriever.store.list_memories(
                    statuses=["disputed"],
                    subject=top.node.subject,
                    attribute=top.node.attribute,
                ):
                    if m.context == top.node.context and m.id not in {p.node.id for p in disputed_peers}:
                        if self.retriever.is_valid_as_of(m, as_of):
                            disputed_peers.append(
                                RetrievedMemory(
                                    node=m,
                                    score=top.score,
                                    semantic_score=top.semantic_score,
                                    temporal_confidence=m.confidence,
                                    provenance_summary="",
                                )
                            )

            sides = " | ".join(
                f"{p.node.value} (source: {p.node.source}, conf={p.temporal_confidence:.2f})"
                for p in disputed_peers
            )
            draft = (
                f"Disputed for {top.node.subject} {top.node.attribute} [{top.node.context}]: "
                f"{sides} (status: disputed)."
            )
            facts = [p.node for p in disputed_peers]
            text_out, polished = self._polish_with_llm(question, draft, facts) if use_llm_polish else (draft, False)
            return SynthesizedAnswer(
                question=question,
                answer_text=text_out,
                value=" | ".join(p.node.value for p in disputed_peers),
                status="disputed",
                confidence=round(min(p.temporal_confidence for p in disputed_peers), 4),
                valid_from=min(p.node.valid_from for p in disputed_peers),
                valid_to=None,
                sources=list(dict.fromkeys(s for p in disputed_peers for s in (p.node.corroborating_sources or [p.node.source]))),
                needs_review=True,
                citations=[self._build_citation(p) for p in disputed_peers],
                used_llm_polish=polished,
            )

        n = top.node
        sources = list(dict.fromkeys(n.corroborating_sources or [n.source]))
        window = f"{n.valid_from} to {n.valid_to or 'present'}"
        draft = (
            f"{n.subject} {n.attribute}: {n.value} [{n.context}] "
            f"(status: {n.status}, valid: {window}, sources: {', '.join(sources)})"
        )
        if n.needs_review:
            draft += " [NEEDS REVIEW]"
        text_out, polished = self._polish_with_llm(question, draft, [n]) if use_llm_polish else (draft, False)

        return SynthesizedAnswer(
            question=question,
            answer_text=text_out,
            value=n.value,
            status=n.status,
            confidence=top.temporal_confidence,
            valid_from=n.valid_from,
            valid_to=n.valid_to,
            sources=sources,
            needs_review=n.needs_review,
            citations=[self._build_citation(top)],
            used_llm_polish=polished,
        )
