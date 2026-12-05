"""Entity & attribute normalization using persisted embeddings, fuzzy/BM25 match, and token-diff guard."""

from __future__ import annotations

import re
from typing import Optional

import numpy as np
from rapidfuzz import fuzz

from memorymesh.config import (
    ATTRIBUTE_SIMILARITY_THRESHOLD,
    BORDERLINE_ENTITY_HIGH,
    BORDERLINE_ENTITY_LOW,
    EMBEDDING_MODEL,
    ENABLE_ENTITY_LLM_ADJUDICATION,
    ENTITY_GUARD,
    ENTITY_QUALIFIER_TOKENS,
    ENTITY_SIMILARITY_THRESHOLD,
    FUZZY_MATCH_THRESHOLD,
)
from memorymesh.llm_router import FreeLLMRouter
from memorymesh.retrieval.embedding_store import PersistentEmbeddingStore
from memorymesh.schema import MemoryStore

DEFAULT_ENTITY_ALIASES = {
    "server a": "ServerA",
    "server-a": "ServerA",
    "srv-a": "ServerA",
    "server_a": "ServerA",
    "server b": "ServerB",
    "server-b": "ServerB",
    "srv-b": "ServerB",
    "auth service": "AuthService",
    "auth svc": "AuthService",
    "auth-service": "AuthService",
    "auth_service": "AuthService",
    "payments db": "PaymentsDB",
    "payments-db": "PaymentsDB",
    "payment database": "PaymentsDB",
    "billing api": "BillingAPI",
    "billing-api": "BillingAPI",
    "cache cluster": "CacheCluster",
    "redis cache": "CacheCluster",
    "ingress gateway": "IngressGateway",
    "api gateway": "IngressGateway",
    "worker pool": "WorkerPool",
    "celery workers": "WorkerPool",
}

DEFAULT_ATTRIBUTE_ALIASES = {
    "py_version": "python_version",
    "python": "python_version",
    "python_runtime": "python_version",
    "runtime_python": "python_version",
    "service_owner": "owner",
    "maintained_by": "owner",
    "team_owner": "owner",
    "os": "base_os",
    "operating_system": "base_os",
    "linux_distro": "base_os",
    "tls": "tls_version",
    "ssl_version": "tls_version",
    "db_engine": "database_engine",
    "engine_version": "database_engine",
    "replicas": "replica_count",
    "instances": "replica_count",
    "dependency_pkg": "sdk_dependency",
    "supported_runtime": "supported_python",
    "signing_algo": "signing_algorithm",
    "endpoint_region": "region",
    "broker_retention": "retention_policy",
    "retention": "retention_policy",
}

FILLER_ENTITY_WORDS = {"the", "a", "an", "svc", "service", "proxy", "broker", "api", "db"}


def _clean_token(text: str) -> str:
    return re.sub(r"[\s_-]+", "", text.strip().lower())


def split_identifier_tokens(text: str) -> list[str]:
    """Split CamelCase / snake_case / hyphenated names into lowercase tokens."""
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text.strip())
    return [t for t in re.split(r"[\s_\-.:/]+", spaced.lower()) if t]


def _strip_filler_tokens(tokens: list[str]) -> list[str]:
    stripped = [t for t in tokens if t not in FILLER_ENTITY_WORDS]
    return stripped or tokens


def _split_suffix(text: str) -> tuple[str, str]:
    compact = _clean_token(text)
    m = re.match(r"^(.*?)([0-9]+|[a-z])$", compact)
    if m and len(m.group(1)) >= 3:
        return m.group(1), m.group(2)
    return compact, ""


def _has_conflicting_identifier(a: str, b: str, guard_mode: str = ENTITY_GUARD) -> bool:
    """Prevent merging distinct qualified entities (ServerA/B, ServerEast/West, AuthAlpha/Beta)."""
    if guard_mode == "suffix":
        base_a, suf_a = _split_suffix(a)
        base_b, suf_b = _split_suffix(b)
        return bool(suf_a and suf_b and base_a == base_b and suf_a != suf_b)

    # token_diff mode
    toks_a = split_identifier_tokens(a)
    toks_b = split_identifier_tokens(b)
    set_a = set(toks_a)
    set_b = set(toks_b)
    diff_tokens = set_a ^ set_b
    for tok in diff_tokens:
        if tok in ENTITY_QUALIFIER_TOKENS or tok.isdigit():
            return True
    # Also retain single-letter suffix guard when concatenated without CamelCase
    base_a, suf_a = _split_suffix(a)
    base_b, suf_b = _split_suffix(b)
    if suf_a and suf_b and base_a == base_b and suf_a != suf_b:
        return True
    return False


class EntityNormalizer:
    """Normalize entity subjects and attributes using persisted embeddings + fuzzy/token guard."""

    def __init__(
        self,
        store: MemoryStore,
        model_name: str = EMBEDDING_MODEL,
        entity_guard: str = ENTITY_GUARD,
        llm_router: Optional[FreeLLMRouter] = None,
        enable_llm_adjudication: bool = ENABLE_ENTITY_LLM_ADJUDICATION,
        enable_embeddings: bool = True,
    ):
        self.store = store
        self.model_name = model_name
        self.entity_guard = entity_guard
        self.llm_router = llm_router
        self.enable_llm_adjudication = enable_llm_adjudication
        self.enable_embeddings = enable_embeddings
        self.embedding_store = PersistentEmbeddingStore(store.conn, store._lock, model_name=model_name)

    def embed(self, text: str) -> Optional[np.ndarray]:
        if not self.enable_embeddings:
            return None
        return self.embedding_store.encode(text)

    def cosine_similarity(self, a: str, b: str) -> float:
        if not self.enable_embeddings:
            return 0.0
        sim = self.embedding_store.cosine_similarity(a, b)
        if sim is None:
            return fuzz.ratio(a.lower(), b.lower()) / 100.0
        return sim

    def normalize_subject(self, raw_subject: str) -> str:
        cleaned = raw_subject.strip()
        lowered = cleaned.lower()

        db_aliases = self.store.get_aliases("subject")
        if lowered in db_aliases:
            return db_aliases[lowered]
        if lowered in DEFAULT_ENTITY_ALIASES:
            canonical = DEFAULT_ENTITY_ALIASES[lowered]
            self.store.register_alias(lowered, canonical, "subject")
            return canonical

        existing_subjects = sorted({m.subject for m in self.store.list_memories()})
        if not existing_subjects:
            return cleaned

        # Punctuation/filler-insensitive exact match (respecting token_diff guard)
        compact = _clean_token(cleaned)
        core_tokens = "".join(_strip_filler_tokens(split_identifier_tokens(cleaned)))
        for cand in existing_subjects:
            if _has_conflicting_identifier(cleaned, cand, self.entity_guard):
                continue
            cand_core = "".join(_strip_filler_tokens(split_identifier_tokens(cand)))
            if _clean_token(cand) == compact or (core_tokens and core_tokens == cand_core):
                self.store.register_alias(lowered, cand, "subject")
                return cand

        # Hybrid fuzzy + persisted embedding match
        best_cand = None
        best_score = 0.0
        cleaned_core_str = " ".join(_strip_filler_tokens(split_identifier_tokens(cleaned)))
        for cand in existing_subjects:
            if _has_conflicting_identifier(cleaned, cand, self.entity_guard):
                continue
            cand_core_str = " ".join(_strip_filler_tokens(split_identifier_tokens(cand)))
            fuzzy_score = max(
                fuzz.ratio(lowered, cand.lower()),
                fuzz.ratio(cleaned_core_str, cand_core_str),
            )
            embed_score = self.cosine_similarity(
                cleaned_core_str or cleaned.replace("_", " "),
                cand_core_str or cand.replace("_", " "),
            )
            if fuzzy_score >= FUZZY_MATCH_THRESHOLD or embed_score >= ENTITY_SIMILARITY_THRESHOLD:
                combined = max(fuzzy_score / 100.0, embed_score)
                if (
                    self.enable_llm_adjudication
                    and self.llm_router is not None
                    and BORDERLINE_ENTITY_LOW <= combined <= BORDERLINE_ENTITY_HIGH
                ):
                    verdict = self.llm_router.adjudicate_entity_merge(cleaned, cand)
                    if verdict is False:
                        continue
                if combined > best_score:
                    best_score = combined
                    best_cand = cand
            elif (
                self.enable_llm_adjudication
                and self.llm_router is not None
                and max(fuzzy_score / 100.0, embed_score) >= BORDERLINE_ENTITY_LOW
            ):
                combined = max(fuzzy_score / 100.0, embed_score)
                verdict = self.llm_router.adjudicate_entity_merge(cleaned, cand)
                if verdict is True and combined > best_score:
                    best_score = combined
                    best_cand = cand

        if best_cand is not None:
            self.store.register_alias(lowered, best_cand, "subject")
            return best_cand
        return cleaned

    def normalize_attribute(self, raw_attribute: str) -> str:
        cleaned = raw_attribute.strip().lower().replace(" ", "_").replace("-", "_")

        db_aliases = self.store.get_aliases("attribute")
        if cleaned in db_aliases:
            return db_aliases[cleaned]
        if cleaned in DEFAULT_ATTRIBUTE_ALIASES:
            canonical = DEFAULT_ATTRIBUTE_ALIASES[cleaned]
            self.store.register_alias(cleaned, canonical, "attribute")
            return canonical

        existing_attrs = sorted({m.attribute for m in self.store.list_memories()})
        if not existing_attrs:
            return cleaned
        if cleaned in existing_attrs:
            return cleaned

        best_cand = None
        best_score = 0.0
        for cand in existing_attrs:
            fuzzy_score = fuzz.ratio(cleaned, cand)
            embed_score = self.cosine_similarity(cleaned.replace("_", " "), cand.replace("_", " "))
            if fuzzy_score >= FUZZY_MATCH_THRESHOLD or embed_score >= ATTRIBUTE_SIMILARITY_THRESHOLD:
                combined = max(fuzzy_score / 100.0, embed_score)
                if combined > best_score:
                    best_score = combined
                    best_cand = cand

        if best_cand is not None:
            self.store.register_alias(cleaned, best_cand, "attribute")
            return best_cand
        return cleaned

    def normalize_context(self, raw_context: str) -> str:
        c = raw_context.strip().lower()
        if c in {"production", "prd", "live"}:
            return "prod"
        if c in {"stage", "stg", "preprod"}:
            return "staging"
        if c in {"development", "local"}:
            return "dev"
        if c in {"all", "default", ""}:
            return "global"
        return c
