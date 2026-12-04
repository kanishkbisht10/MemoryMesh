"""Free Gemini + Groq LLM router with rate limiting, exponential backoff, batching, and resumable caching."""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Callable, Optional

import httpx

from memorymesh.config import (
    BASE_DIR,
    EXTRACTION_BATCH_SIZE,
    LLM_MAX_RETRIES,
    LLM_PROVIDER_LIMITS,
    LLM_RETRY_BASE_SEC,
    LLM_ROUTER_CACHE_PATH,
)


class RateLimitExhausted(RuntimeError):
    """Raised when a provider exceeds its configured daily quota."""


def load_local_dotenv(env_path: Optional[Path] = None) -> None:
    """Load key=value pairs from .env into os.environ without external deps."""
    path = env_path or (BASE_DIR / ".env")
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        key = k.strip()
        val = v.strip().strip('"').strip("'")
        if key and val and key not in os.environ:
            os.environ[key] = val


class ProviderRateLimiter:
    """Thread-safe sliding-window RPM and RPD limiter for free-tier APIs."""

    def __init__(self, rpm: int = 14, rpd: int = 1400, clock: Callable[[], float] = time.monotonic):
        self.rpm = max(1, rpm)
        self.rpd = max(1, rpd)
        self._clock = clock
        self._minute_window: deque[float] = deque()
        self._day_window: deque[float] = deque()
        self._lock = threading.Lock()

    def acquire(self, sleep_fn: Callable[[float], None] = time.sleep) -> None:
        while True:
            wait_sec = 0.0
            with self._lock:
                now = self._clock()
                while self._minute_window and now - self._minute_window[0] >= 60.0:
                    self._minute_window.popleft()
                while self._day_window and now - self._day_window[0] >= 86400.0:
                    self._day_window.popleft()

                if len(self._day_window) >= self.rpd:
                    raise RateLimitExhausted(f"Daily quota ({self.rpd} RPD) reached.")

                if len(self._minute_window) < self.rpm:
                    self._minute_window.append(now)
                    self._day_window.append(now)
                    return

                wait_sec = max(0.05, 60.0 - (now - self._minute_window[0]) + 0.02)
            sleep_fn(wait_sec)


def _strip_code_fences(raw: str) -> str:
    txt = raw.strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", txt)
        txt = re.sub(r"\s*```$", "", txt)
    return txt.strip()


def _extract_json_blob(raw: str) -> Any:
    txt = _strip_code_fences(raw)
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        pass
    for open_ch, close_ch in (("[", "]"), ("{", "}")):
        i = txt.find(open_ch)
        j = txt.rfind(close_ch)
        if i != -1 and j > i:
            return json.loads(txt[i : j + 1])
    raise json.JSONDecodeError("No JSON object or array found", txt, 0)


class FreeLLMRouter:
    """Resumable Gemini -> Groq router with backoff, batching, JSON repair, and cross-provider judging."""

    def __init__(
        self,
        cache_path: Path | str = LLM_ROUTER_CACHE_PATH,
        provider_limits: Optional[dict[str, dict[str, Any]]] = None,
        max_retries: int = LLM_MAX_RETRIES,
        retry_base_sec: float = LLM_RETRY_BASE_SEC,
        sleep_fn: Callable[[float], None] = time.sleep,
        transport_fn: Optional[Callable[[str, str, str], str]] = None,
    ):
        load_local_dotenv()
        self.cache_path = Path(cache_path)
        self.limits = provider_limits or LLM_PROVIDER_LIMITS
        self.max_retries = max_retries
        self.retry_base_sec = retry_base_sec
        self._sleep = sleep_fn
        self._transport_fn = transport_fn
        self._lock = threading.Lock()
        self._limiters = {
            name: ProviderRateLimiter(int(cfg["rpm"]), int(cfg["rpd"]))
            for name, cfg in self.limits.items()
        }
        self._cache: dict[str, Any] = self._load_cache()

    def _load_cache(self) -> dict[str, Any]:
        if not self.cache_path.exists():
            return {}
        try:
            data = json.loads(self.cache_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_cache(self) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(json.dumps(self._cache, indent=2), encoding="utf-8")

    @staticmethod
    def _cache_key(task: str, prompt: str, provider_tag: str = "auto") -> str:
        raw = f"{provider_tag}|{task}|{prompt}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def available_providers(self, excluded: tuple[str, ...] = ()) -> list[str]:
        if self._transport_fn is not None:
            return [p for p in ("gemini", "groq") if p not in excluded]
        avail: list[str] = []
        if "gemini" not in excluded and os.getenv("GEMINI_API_KEY", "").strip():
            avail.append("gemini")
        if "groq" not in excluded and os.getenv("GROQ_API_KEY", "").strip():
            avail.append("groq")
        return avail

    def _post_provider(self, provider: str, prompt: str) -> str:
        if self._transport_fn is not None:
            model = str(self.limits[provider]["model"])
            return self._transport_fn(provider, model, prompt)

        model = str(self.limits[provider]["model"])
        if provider == "gemini":
            key = os.getenv("GEMINI_API_KEY", "").strip()
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            resp = httpx.post(
                url,
                json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.0}},
                timeout=30.0,
            )
            resp.raise_for_status()
            return resp.json()["candidates"][0]["content"]["parts"][0]["text"]

        if provider == "groq":
            key = os.getenv("GROQ_API_KEY", "").strip()
            resp = httpx.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "model": model,
                    "temperature": 0.0,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=30.0,
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]

        raise ValueError(f"Unsupported provider: {provider}")

    def complete_text(
        self,
        prompt: str,
        task: str = "general",
        provider_order: tuple[str, ...] = ("gemini", "groq"),
        excluded_providers: tuple[str, ...] = (),
        use_cache: bool = True,
    ) -> dict[str, Any]:
        """Call Gemini then Groq with rate limiting, exponential backoff, and resumable hash cache."""
        key = self._cache_key(task, prompt, "|".join(provider_order) + "!" + "|".join(excluded_providers))
        if use_cache:
            with self._lock:
                if key in self._cache:
                    entry = dict(self._cache[key])
                    entry["cached"] = True
                    return entry

        avail = set(self.available_providers(excluded=excluded_providers))
        ordered = [p for p in provider_order if p in avail]
        if not ordered:
            return {"ok": False, "provider": "none", "text": "", "cached": False, "error": "No live API key available."}

        errors: list[str] = []
        for provider in ordered:
            limiter = self._limiters.get(provider)
            for attempt in range(self.max_retries):
                try:
                    if limiter is not None:
                        limiter.acquire(sleep_fn=self._sleep)
                    text = self._post_provider(provider, prompt)
                    out = {"ok": True, "provider": provider, "text": text, "cached": False}
                    if use_cache:
                        with self._lock:
                            self._cache[key] = out
                            self._save_cache()
                    return out
                except RateLimitExhausted as exc:
                    errors.append(f"{provider}: {exc}")
                    break
                except Exception as exc:
                    errors.append(f"{provider}[attempt {attempt + 1}]: {exc}")
                    if attempt + 1 < self.max_retries:
                        self._sleep(self.retry_base_sec * (2 ** attempt))

        return {"ok": False, "provider": "none", "text": "", "cached": False, "error": " | ".join(errors)}

    def complete_json(
        self,
        prompt: str,
        task: str = "json_task",
        provider_order: tuple[str, ...] = ("gemini", "groq"),
        excluded_providers: tuple[str, ...] = (),
    ) -> dict[str, Any]:
        """Request strict JSON and issue one repair retry if parsing fails."""
        res = self.complete_text(
            prompt=prompt,
            task=task,
            provider_order=provider_order,
            excluded_providers=excluded_providers,
        )
        if not res["ok"]:
            return {"ok": False, "provider": res["provider"], "data": None, "cached": res["cached"], "error": res.get("error", "")}

        try:
            return {"ok": True, "provider": res["provider"], "data": _extract_json_blob(res["text"]), "cached": res["cached"]}
        except Exception:
            repair_prompt = (
                "Fix the following output into valid strict JSON matching the requested schema. "
                "Output ONLY valid JSON, no prose.\n\n"
                f"Malformed output:\n{res['text'][:3000]}"
            )
            rep = self.complete_text(
                prompt=repair_prompt,
                task=f"{task}_repair",
                provider_order=(res["provider"],) if res["provider"] in self.limits else provider_order,
                excluded_providers=excluded_providers,
            )
            if rep["ok"]:
                try:
                    return {"ok": True, "provider": rep["provider"], "data": _extract_json_blob(rep["text"]), "cached": rep["cached"]}
                except Exception as exc:
                    return {"ok": False, "provider": rep["provider"], "data": None, "cached": False, "error": f"JSON repair failed: {exc}"}
            return {"ok": False, "provider": res["provider"], "data": None, "cached": False, "error": "JSON parse failed"}

    def extract_claims_batch(
        self,
        messages: list[dict[str, Any]],
        few_shot_examples: Optional[list[dict[str, str]]] = None,
        batch_size: int = EXTRACTION_BATCH_SIZE,
    ) -> dict[str, dict[str, Any]]:
        """Extract claims in batches of 6-10 messages with per-message resumable caching."""
        results: dict[str, dict[str, Any]] = {}
        pending: list[dict[str, Any]] = []

        for msg in messages:
            mid = str(msg.get("id") or hashlib.sha256(msg["text"].encode("utf-8")).hexdigest()[:12])
            mkey = self._cache_key("msg_extract_v1", f"{msg['timestamp']}|{msg['text']}", "batch")
            with self._lock:
                if mkey in self._cache:
                    results[mid] = self._cache[mkey]
                    continue
            pending.append({**msg, "_mid": mid, "_mkey": mkey})

        if not pending or not self.available_providers():
            return results

        shot_block = ""
        if few_shot_examples:
            shot_block = "Few-shot examples:\n" + json.dumps(few_shot_examples, indent=2) + "\n\n"

        bs = max(1, min(10, batch_size))
        for start in range(0, len(pending), bs):
            chunk = pending[start : start + bs]
            items_payload = [
                {"id": m["_mid"], "timestamp": m["timestamp"], "text": m["text"]}
                for m in chunk
            ]
            prompt = (
                "Extract structured factual claims from each engineering or memory message.\n"
                "Return ONLY a JSON object mapping each message 'id' to a list of claim objects:\n"
                '{"<id>": [{"subject": str, "attribute": str, "value": str, "time": "ISO-8601", "context": "global|prod|staging|dev|archive|us-east|eu-west", "certainty": float, "depends_on": [str]}]}.\n'
                "If a message is casual chatter/greeting/distractor with no state claim, map its id to [].\n\n"
                f"{shot_block}"
                f"Messages:\n{json.dumps(items_payload, indent=2)}"
            )
            res = self.complete_json(prompt=prompt, task="batch_extract")
            if not res["ok"] or not isinstance(res["data"], dict):
                continue

            with self._lock:
                for m in chunk:
                    mid = m["_mid"]
                    claims = res["data"].get(mid, [])
                    if isinstance(claims, list):
                        entry = {"claims": claims, "provider": res["provider"]}
                        self._cache[m["_mkey"]] = entry
                        results[mid] = entry
                self._save_cache()

        return results

    def adjudicate_entity_merge(self, name_a: str, name_b: str, sample_context: str = "") -> Optional[bool]:
        """Ask LLM whether two borderline-similar entity names refer to the exact same entity."""
        if not self.available_providers():
            return None
        ordered = tuple(sorted([name_a, name_b]))
        prompt = (
            "Do these two entity names refer to the EXACT same infrastructure service/entity "
            "(just punctuation/wording variation) or two DIFFERENT entities?\n"
            'Reply ONLY JSON: {"same_entity": true|false, "reason": "short"}.\n'
            f"Entity A: {ordered[0]}\nEntity B: {ordered[1]}\nContext: {sample_context[:300]}"
        )
        res = self.complete_json(prompt=prompt, task="entity_adjudicate")
        if res["ok"] and isinstance(res["data"], dict) and "same_entity" in res["data"]:
            return bool(res["data"]["same_entity"])
        return None
