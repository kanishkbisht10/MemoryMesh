"""Phase 4: Multi-claim LLM extraction (Gemini -> Groq -> Ollama -> general rule parser) with repair & cache."""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any, Optional

import httpx

from memorymesh.config import CACHE_PATH, ENABLE_MULTI_CLAIM, GEMINI_MODEL, GROQ_MODEL
from memorymesh.llm_router import FreeLLMRouter
from memorymesh.schema import ExtractedClaim

EXTRACTION_SYSTEM_PROMPT = """You extract structured factual claims from engineering/DevOps messages.
Return ONLY valid JSON: an array of objects (empty [] for pure non-factual chatter). Each object MUST have:
- "subject": short entity name (e.g. "ServerA", "AuthService", "PaymentsDB")
- "attribute": snake_case property (e.g. "python_version", "owner", "base_os", "port")
- "value": concise value string
- "time": ISO-8601 timestamp string (use the provided message timestamp if not explicitly overridden)
- "context": environment/scope string such as "global", "prod", "staging", "dev"
- "certainty": float between 0.0 and 1.0
- "depends_on": list of short "subject:attribute" strings this claim relies on (empty list if none)
No markdown fences, no commentary."""

REPAIR_PROMPT = """The previous output was not valid JSON matching the required claim array schema.
Return ONLY a valid JSON array of claim objects (or [] if no factual claims). No markdown, no explanation."""

_HEDGING_PREFIXES = (
    r"^(?:heard|someone\s+(?:said|mentioned)|rumor\s+(?:in\s+slack\s+)?says|"
    r"chat\s+claims|old\s+(?:thread|export)\s+(?:claims|says)|"
    r"late\s+slack\s+(?:export|log)\s+claims|delayed\s+export\s+says|"
    r"historical\s+doc\s+notes|deployment\s+runbook\s+confirms|"
    r"official\s+architecture\s+doc\s+confirms)\s+(?:that\s+)?"
)

_CHATTER_PATTERNS = (
    r"\?\s*$",
    r"^(?:hey\s+team|reminder:|happy\s+birthday|please\s+remember)\b",
    r"\b(?:coffee\s+run|lunch\s+menu|all-hands|wi-?fi\s+password|expense\s+receipts|zoom\s+link)\b",
)


class ClaimExtractor:
    """Step 1: Extract structured claims via cache -> Gemini -> Groq -> Ollama -> general multi-claim parser."""

    def __init__(
        self,
        cache_path: Path | str = CACHE_PATH,
        enable_multi_claim: bool = ENABLE_MULTI_CLAIM,
        enable_ollama: bool = False,
        llm_router: Optional[FreeLLMRouter] = None,
    ):
        self.cache_path = Path(cache_path)
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.enable_multi_claim = enable_multi_claim
        self.enable_ollama = enable_ollama
        self.llm_router = llm_router
        self.cache: dict[str, list[dict[str, Any]]] = self._load_cache()

    def _load_cache(self) -> dict[str, list[dict[str, Any]]]:
        if self.cache_path.exists():
            try:
                return json.loads(self.cache_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return {}
        return {}

    def save_cache(self) -> None:
        self.cache_path.write_text(
            json.dumps(self.cache, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    @staticmethod
    def make_cache_key(text: str, timestamp: str, message_id: str = "") -> str:
        if message_id:
            return f"id:{message_id}"
        digest = hashlib.sha256(f"{timestamp.strip()}||{text.strip()}".encode("utf-8")).hexdigest()[:16]
        return f"sha:{digest}"

    @staticmethod
    def _strip_json_fences(raw: str) -> str:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)
        return cleaned.strip()

    @staticmethod
    def validate_claims(
        raw_items: Any,
        default_time: str,
        raw_text: str,
        allow_empty: bool = False,
    ) -> list[ExtractedClaim]:
        if isinstance(raw_items, dict):
            raw_items = raw_items.get("claims", [raw_items])
        if not isinstance(raw_items, list):
            raise ValueError("Extractor response must be a JSON array of claims.")

        validated: list[ExtractedClaim] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            subject = str(item.get("subject", "")).strip()
            attribute = str(item.get("attribute", "")).strip().lower().replace(" ", "_")
            value = str(item.get("value", "")).strip()
            if not subject or not attribute or not value:
                continue
            time_val = str(item.get("time") or default_time).strip()
            context = str(item.get("context") or "global").strip().lower()
            try:
                certainty = float(item.get("certainty", 0.9))
            except (TypeError, ValueError):
                certainty = 0.85
            certainty = max(0.05, min(1.0, certainty))
            depends_on = item.get("depends_on") or []
            if not isinstance(depends_on, list):
                depends_on = []
            validated.append(
                ExtractedClaim(
                    subject=subject,
                    attribute=attribute,
                    value=value,
                    time=time_val,
                    context=context,
                    certainty=certainty,
                    depends_on=[str(d).strip() for d in depends_on if str(d).strip()],
                    raw_text=raw_text,
                )
            )
        if not validated and not allow_empty:
            raise ValueError("No valid claims found in extractor output.")
        return validated

    def _parse_json_payload(self, raw_text: str) -> list[dict[str, Any]]:
        parsed = json.loads(self._strip_json_fences(raw_text))
        return parsed if isinstance(parsed, list) else parsed.get("claims", [parsed])

    def _call_gemini(self, text: str, timestamp: str, api_key: str) -> list[dict[str, Any]]:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{GEMINI_MODEL}:generateContent?key={api_key}"
        )
        base_prompt = f"{EXTRACTION_SYSTEM_PROMPT}\n\nMessage timestamp: {timestamp}\nMessage text: {text}"
        last_raw = ""
        for attempt in range(2):
            prompt = base_prompt if attempt == 0 else f"{base_prompt}\n\nPrevious output:\n{last_raw}\n\n{REPAIR_PROMPT}"
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
            }
            resp = httpx.post(url, json=payload, timeout=20.0)
            resp.raise_for_status()
            last_raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            try:
                return self._parse_json_payload(last_raw)
            except Exception:
                if attempt == 1:
                    raise
        return []

    def _call_groq(self, text: str, timestamp: str, api_key: str) -> list[dict[str, Any]]:
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        messages: list[dict[str, str]] = [
            {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
            {"role": "user", "content": f"Message timestamp: {timestamp}\nMessage text: {text}"},
        ]
        for attempt in range(2):
            payload = {"model": GROQ_MODEL, "temperature": 0.0, "messages": messages}
            resp = httpx.post(url, headers=headers, json=payload, timeout=20.0)
            resp.raise_for_status()
            raw_text = resp.json()["choices"][0]["message"]["content"]
            try:
                return self._parse_json_payload(raw_text)
            except Exception:
                if attempt == 1:
                    raise
                messages.append({"role": "assistant", "content": raw_text})
                messages.append({"role": "user", "content": REPAIR_PROMPT})
        return []

    def _call_ollama(self, text: str, timestamp: str, model: str = "llama3.2:3b") -> list[dict[str, Any]]:
        url = "http://127.0.0.1:11434/api/generate"
        prompt = f"{EXTRACTION_SYSTEM_PROMPT}\n\nMessage timestamp: {timestamp}\nMessage text: {text}"
        resp = httpx.post(
            url,
            json={"model": model, "prompt": prompt, "stream": False, "format": "json"},
            timeout=2.0,
        )
        resp.raise_for_status()
        return self._parse_json_payload(resp.json().get("response", "[]"))

    @staticmethod
    def _clean_subject_phrase(raw: str) -> str:
        s = re.sub(r"^(?:the|a|an)\s+", "", raw.strip(), flags=re.IGNORECASE)
        s = re.sub(r"\s+(?:svc|service|proxy|broker)$", "", s, flags=re.IGNORECASE)
        s = s.strip()
        # Preserve CamelCase if already capitalized; otherwise title-case words cleanly
        if any(c.isupper() for c in s):
            return s
        return "".join(w.capitalize() for w in re.split(r"[\s_-]+", s) if w)

    @staticmethod
    def _extract_context_and_strip(text: str) -> tuple[str, str]:
        context = "global"
        cleaned = text.strip().rstrip(".")
        if re.search(
            r"\s+for\s+(?:compatibility|legacy|integration|regression)\s+(?:testing|tests)\s*$",
            cleaned,
            flags=re.IGNORECASE,
        ):
            cleaned = re.sub(
                r"\s+for\s+(?:compatibility|legacy|integration|regression)\s+(?:testing|tests)\s*$",
                "",
                cleaned,
                flags=re.IGNORECASE,
            ).strip()
        m_ctx = re.search(
            r"\s+in\s+(global|prod|production|staging|stage|dev|development|archive|us-east|eu-west)(?:\s+(?:infrastructure|environment|cluster|env|cache))?\s*$",
            cleaned,
            flags=re.IGNORECASE,
        )
        if m_ctx:
            raw_ctx = m_ctx.group(1).lower()
            if raw_ctx == "production":
                context = "prod"
            elif raw_ctx == "stage":
                context = "staging"
            elif raw_ctx == "development":
                context = "dev"
            else:
                context = raw_ctx
            cleaned = cleaned[: m_ctx.start()].strip()
        return cleaned, context

    @staticmethod
    def _extract_dependencies(text: str) -> tuple[str, list[str]]:
        deps: list[str] = []
        m = re.search(
            r"\s+(?:relying\s+on|pinned\s+to|depending\s+on)\s+([A-Za-z][A-Za-z0-9_-]+)\s+([A-Za-z0-9_ ]+?)\s*$",
            text,
            flags=re.IGNORECASE,
        )
        if m:
            dep_subj = m.group(1).strip()
            dep_attr = m.group(2).strip().lower().replace(" ", "_")
            if dep_attr in {"python", "python_runtime"}:
                dep_attr = "python_version"
            elif dep_attr in {"engine"}:
                dep_attr = "database_engine"
            deps.append(f"{dep_subj}:{dep_attr}")
            text = text[: m.start()].strip()
        return text, deps

    @classmethod
    def _extract_single_clause(
        cls,
        clause: str,
        timestamp: str,
        context: str,
        deps: list[str],
    ) -> list[dict[str, Any]]:
        s = clause.strip().rstrip(".")
        if not s:
            return []

        subj_pat = r"(?:the\s+[a-z0-9_-]+\s+(?:svc|service|proxy|broker)|[A-Z][A-Za-z0-9_-]+)"

        # 1. Ownership patterns
        m_own_for = re.match(
            rf"^service\s+owner\s+for\s+({subj_pat})\s+is\s+(.+)$",
            s,
            flags=re.IGNORECASE,
        )
        if m_own_for:
            return [
                {
                    "subject": cls._clean_subject_phrase(m_own_for.group(1)),
                    "attribute": "owner",
                    "value": m_own_for.group(2).strip(),
                    "time": timestamp,
                    "context": context,
                    "certainty": 0.9,
                    "depends_on": deps,
                }
            ]

        m_own1 = re.match(r"^([A-Za-z][A-Za-z0-9 _-]+?)\s+owns\s+([A-Z][A-Za-z0-9_-]+)$", s)
        if m_own1:
            return [
                {
                    "subject": cls._clean_subject_phrase(m_own1.group(2)),
                    "attribute": "owner",
                    "value": m_own1.group(1).strip(),
                    "time": timestamp,
                    "context": context,
                    "certainty": 0.88,
                    "depends_on": deps,
                }
            ]

        m_own2 = re.match(rf"^({subj_pat})\s+(?:is\s+owned\s+by|owner\s+is)\s+(.+)$", s, flags=re.IGNORECASE)
        if m_own2:
            return [
                {
                    "subject": cls._clean_subject_phrase(m_own2.group(1)),
                    "attribute": "owner",
                    "value": m_own2.group(2).strip(),
                    "time": timestamp,
                    "context": context,
                    "certainty": 0.88,
                    "depends_on": deps,
                }
            ]

        # 2. Supported Python constraint pattern
        m_sup = re.match(
            rf"^({subj_pat})\s+(?:supports\s+up\s+to|upgraded\s+supported\s+python\s+to)\s+(Python\s+[0-9.]+)$",
            s,
            flags=re.IGNORECASE,
        )
        if m_sup:
            return [
                {
                    "subject": cls._clean_subject_phrase(m_sup.group(1)),
                    "attribute": "supported_python",
                    "value": m_sup.group(2).strip(),
                    "time": timestamp,
                    "context": context,
                    "certainty": 0.92,
                    "depends_on": deps,
                }
            ]

        # 3. Python runtime pattern
        m_py = re.match(
            rf"^({subj_pat})\s+(?:uses|runs|upgraded\s+to|now\s+uses|is\s+on)\s+(Python\s+v?[0-9.]+(?:\s+on\s+[A-Za-z0-9. ]+)?)$",
            s,
            flags=re.IGNORECASE,
        )
        if m_py:
            return [
                {
                    "subject": cls._clean_subject_phrase(m_py.group(1)),
                    "attribute": "python_version",
                    "value": m_py.group(2).strip(),
                    "time": timestamp,
                    "context": context,
                    "certainty": 0.92,
                    "depends_on": deps,
                }
            ]

        # 4. Base OS / DB engine / metrics port / instance type / timeout / compression / encryption
        m_os = re.match(rf"^({subj_pat})\s+(?:runs\s+on|uses)\s+(Ubuntu\s+[0-9.]+(?:\s+LTS)?)$", s, flags=re.IGNORECASE)
        if m_os:
            return [
                {
                    "subject": cls._clean_subject_phrase(m_os.group(1)),
                    "attribute": "base_os",
                    "value": m_os.group(2).strip(),
                    "time": timestamp,
                    "context": context,
                    "certainty": 0.9,
                    "depends_on": deps,
                }
            ]

        m_db = re.match(
            rf"^({subj_pat})\s+(?:uses|runs|migrated\s+to|upgraded\s+to|is\s+on)\s+"
            r"((?:PostgreSQL|Postgres|MySQL|SQLite|MariaDB|MongoDB|DynamoDB)(?:\s+[0-9.]+)?)$",
            s,
            flags=re.IGNORECASE,
        )
        if m_db:
            return [
                {
                    "subject": cls._clean_subject_phrase(m_db.group(1)),
                    "attribute": "database_engine",
                    "value": m_db.group(2).strip(),
                    "time": timestamp,
                    "context": context,
                    "certainty": 0.9,
                    "depends_on": deps,
                }
            ]

        m_mport = re.match(rf"^({subj_pat})\s+(?:exposes\s+metrics\s+on\s+port|metrics\s+port\s+(?:is|updated\s+to))\s+(\d+)$", s, flags=re.IGNORECASE)
        if m_mport:
            return [
                {
                    "subject": cls._clean_subject_phrase(m_mport.group(1)),
                    "attribute": "metrics_port",
                    "value": m_mport.group(2).strip(),
                    "time": timestamp,
                    "context": context,
                    "certainty": 0.9,
                    "depends_on": deps,
                }
            ]

        m_port = re.match(rf"^({subj_pat})\s+uses\s+port\s+(\d+)$", s, flags=re.IGNORECASE)
        if m_port:
            return [
                {
                    "subject": cls._clean_subject_phrase(m_port.group(1)),
                    "attribute": "port",
                    "value": m_port.group(2).strip(),
                    "time": timestamp,
                    "context": context,
                    "certainty": 0.9,
                    "depends_on": deps,
                }
            ]

        m_inst = re.match(rf"^({subj_pat})\s+uses\s+([a-z0-9._-]+)\s+instances$", s, flags=re.IGNORECASE)
        if m_inst:
            return [
                {
                    "subject": cls._clean_subject_phrase(m_inst.group(1)),
                    "attribute": "instance_type",
                    "value": m_inst.group(2).strip(),
                    "time": timestamp,
                    "context": context,
                    "certainty": 0.9,
                    "depends_on": deps,
                }
            ]

        m_comp = re.match(rf"^({subj_pat})\s+uses\s+([A-Za-z0-9._-]+)\s+compression$", s, flags=re.IGNORECASE)
        if m_comp:
            return [
                {
                    "subject": cls._clean_subject_phrase(m_comp.group(1)),
                    "attribute": "compression",
                    "value": m_comp.group(2).strip(),
                    "time": timestamp,
                    "context": context,
                    "certainty": 0.9,
                    "depends_on": deps,
                }
            ]

        m_enc = re.match(rf"^({subj_pat})\s+enables\s+encryption\s+([A-Za-z0-9._-]+)$", s, flags=re.IGNORECASE)
        if m_enc:
            return [
                {
                    "subject": cls._clean_subject_phrase(m_enc.group(1)),
                    "attribute": "encryption",
                    "value": m_enc.group(2).strip(),
                    "time": timestamp,
                    "context": context,
                    "certainty": 0.9,
                    "depends_on": deps,
                }
            ]

        m_sign = re.match(rf"^({subj_pat})\s+(?:uses|switched\s+signing\s+algo\s+to)\s+(RSA-\d+|Ed\d+)(?:\s+signing)?$", s, flags=re.IGNORECASE)
        if m_sign:
            return [
                {
                    "subject": cls._clean_subject_phrase(m_sign.group(1)),
                    "attribute": "signing_algorithm",
                    "value": m_sign.group(2).strip(),
                    "time": timestamp,
                    "context": context,
                    "certainty": 0.9,
                    "depends_on": deps,
                }
            ]

        # 5. TLS / general "<Subj> enforces <attr> <val>" or "<Subj> <attr> (verb) <val>"
        m_tls = re.match(rf"^({subj_pat})\s+(?:enforces|uses)\s+(TLS\s+[0-9.]+)$", s, flags=re.IGNORECASE)
        if m_tls:
            return [
                {
                    "subject": cls._clean_subject_phrase(m_tls.group(1)),
                    "attribute": "tls_version",
                    "value": m_tls.group(2).strip(),
                    "time": timestamp,
                    "context": context,
                    "certainty": 0.9,
                    "depends_on": deps,
                }
            ]

        m_to = re.match(rf"^({subj_pat})\s+timeout\s+([0-9]+[a-zA-Z]+)$", s, flags=re.IGNORECASE)
        if m_to:
            return [
                {
                    "subject": cls._clean_subject_phrase(m_to.group(1)),
                    "attribute": "timeout",
                    "value": m_to.group(2).strip(),
                    "time": timestamp,
                    "context": context,
                    "certainty": 0.9,
                    "depends_on": deps,
                }
            ]

        # Verb-before-attribute updates: "<Subj> updated metrics port to 9200"
        m_upd_attr = re.match(
            rf"^({subj_pat})\s+(?:updated|changed|upgraded|migrated|set|raised|switched)\s+"
            r"(?:the\s+|its\s+)?([a-zA-Z][a-zA-Z0-9_ -]{1,35}?)\s+to\s+(.+)$",
            s,
            flags=re.IGNORECASE,
        )
        if m_upd_attr:
            raw_attr = m_upd_attr.group(2).strip().lower().replace(" ", "_")
            val = re.sub(
                r"\s+in\s+(?:January|February|March|April|May|June)\s*$",
                "",
                m_upd_attr.group(3).strip(),
                flags=re.IGNORECASE,
            )
            claim_ctx = context
            if raw_attr in {"region", "endpoint_region"} and claim_ctx == "global" and re.match(
                r"^(?:us|eu|ap)-(?:east|west|central|south|north)(?:-\d+)?$",
                val.strip(),
                flags=re.IGNORECASE,
            ):
                claim_ctx = val.strip().lower()
            return [
                {
                    "subject": cls._clean_subject_phrase(m_upd_attr.group(1)),
                    "attribute": raw_attr,
                    "value": val.strip(),
                    "time": timestamp,
                    "context": claim_ctx,
                    "certainty": 0.88,
                    "depends_on": deps,
                }
            ]

        # General "<Subj> <attr> <action_verb> <value>"
        m_gen = re.match(
            rf"^({subj_pat})\s+([a-zA-Z][a-zA-Z0-9_ -]{{1,35}}?)\s+"
            r"(?:is|are|was|upgraded\s+to|updated\s+to|changed\s+to|migrated\s+to|"
            r"increased\s+to|scaled\s+to|raised\s+to|switched\s+to|set\s+to|=)\s+(.+)$",
            s,
            flags=re.IGNORECASE,
        )
        if m_gen:
            raw_attr = m_gen.group(2).strip().lower().replace(" ", "_")
            # Remove filler like "in January" from trailing value
            val = re.sub(r"\s+in\s+(?:January|February|March|April|May|June)\s*$", "", m_gen.group(3).strip(), flags=re.IGNORECASE)
            claim_ctx = context
            if raw_attr in {"region", "endpoint_region"} and claim_ctx == "global" and re.match(
                r"^(?:us|eu|ap)-(?:east|west|central|south|north)(?:-\d+)?$",
                val.strip(),
                flags=re.IGNORECASE,
            ):
                claim_ctx = val.strip().lower()
            return [
                {
                    "subject": cls._clean_subject_phrase(m_gen.group(1)),
                    "attribute": raw_attr,
                    "value": val.strip(),
                    "time": timestamp,
                    "context": claim_ctx,
                    "certainty": 0.85,
                    "depends_on": deps,
                }
            ]

        return []

    @classmethod
    def _split_clauses(cls, text: str, subject_hint: Optional[str]) -> list[str]:
        """Split compound factual sentences into single-claim clauses carrying subject forward."""
        # Case A: "<Clause1> with timeout <val>"
        m_with = re.match(r"^(.+?)\s+with\s+(timeout\s+[0-9]+[a-zA-Z]+)$", text, flags=re.IGNORECASE)
        if m_with and subject_hint:
            return [m_with.group(1).strip(), f"{subject_hint} {m_with.group(2).strip()}"]

        # Case B: "<Clause1> and <verb/attr clause2>"
        m_and = re.match(
            r"^(.+?)\s+and\s+((?:exposes|enables|uses|runs|updated|supports)\b.+)$",
            text,
            flags=re.IGNORECASE,
        )
        if m_and and subject_hint:
            return [m_and.group(1).strip(), f"{subject_hint} {m_and.group(2).strip()}"]

        return [text]

    @classmethod
    def _fallback_extract(
        cls,
        text: str,
        timestamp: str,
        enable_multi_claim: bool = True,
    ) -> list[dict[str, Any]]:
        """General multi-clause offline extractor; returns [] for non-factual chatter."""
        raw = text.strip()
        if not raw:
            return []
        for pat in _CHATTER_PATTERNS:
            if re.search(pat, raw, flags=re.IGNORECASE):
                return []

        stripped_ctx, context = cls._extract_context_and_strip(raw)
        stripped_dep, deps = cls._extract_dependencies(stripped_ctx)
        # Strip hedging / reporting prefixes cleanly
        core = re.sub(_HEDGING_PREFIXES, "", stripped_dep, flags=re.IGNORECASE).strip()
        # Strip trailing "in <context>" again if hedging concealed it or inner clause had it
        core = core.rstrip(".")

        m_subj = re.match(
            r"^(the\s+[a-z0-9_-]+\s+(?:svc|service|proxy|broker)|[A-Z][A-Za-z0-9_-]+)\b",
            core,
            flags=re.IGNORECASE,
        )
        subj_hint = m_subj.group(1) if m_subj else None

        clauses = cls._split_clauses(core, subj_hint) if enable_multi_claim else [core]
        claims: list[dict[str, Any]] = []
        for cl in clauses:
            claims.extend(cls._extract_single_clause(cl, timestamp, context, deps))

        return claims

    def extract(
        self,
        text: str,
        timestamp: str,
        message_id: str = "",
        use_live_api: bool = True,
    ) -> tuple[list[ExtractedClaim], str]:
        """Return (claims, extraction_backend)."""
        key = self.make_cache_key(text, timestamp, message_id)
        if key in self.cache:
            claims = self.validate_claims(self.cache[key], timestamp, text, allow_empty=True)
            return claims, "cache"

        content_key = self.make_cache_key(text, timestamp, "")
        if content_key in self.cache:
            claims = self.validate_claims(self.cache[content_key], timestamp, text, allow_empty=True)
            return claims, "cache"

        backend = "offline_fallback"
        raw_claims: Optional[list[dict[str, Any]]] = None

        if use_live_api:
            if self.llm_router is not None:
                prompt = f"{EXTRACTION_SYSTEM_PROMPT}\n\nMessage timestamp: {timestamp}\nMessage text: {text}"
                r_out = self.llm_router.complete_json(prompt=prompt, task="single_extract")
                if r_out.get("ok") and r_out.get("data") is not None:
                    data = r_out["data"]
                    raw_claims = data if isinstance(data, list) else data.get("claims", [data])
                    backend = f"router:{r_out.get('provider', 'llm')}"
            gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
            groq_key = os.getenv("GROQ_API_KEY", "").strip()
            if raw_claims is None and gemini_key:
                try:
                    raw_claims = self._call_gemini(text, timestamp, gemini_key)
                    backend = "gemini"
                except Exception:
                    raw_claims = None
            if raw_claims is None and groq_key:
                try:
                    raw_claims = self._call_groq(text, timestamp, groq_key)
                    backend = "groq"
                except Exception:
                    raw_claims = None
            if raw_claims is None and self.enable_ollama:
                try:
                    raw_claims = self._call_ollama(text, timestamp)
                    backend = "ollama"
                except Exception:
                    raw_claims = None

        if raw_claims is None:
            raw_claims = self._fallback_extract(text, timestamp, enable_multi_claim=self.enable_multi_claim)
            backend = "offline_fallback"

        claims = self.validate_claims(raw_claims, timestamp, text, allow_empty=True)
        self.cache[key] = [c.to_dict() for c in claims]
        self.save_cache()
        return claims, backend
