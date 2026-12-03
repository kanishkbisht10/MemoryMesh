"""Phase 4: Per-attribute decay half-life and tie-window policies."""

from __future__ import annotations

from dataclasses import dataclass

from memorymesh.config import TIME_DECAY_HALF_LIFE_DAYS, TIME_TIE_HOURS


@dataclass(frozen=True)
class AttributePolicy:
    decay_half_life_days: float
    tie_window_hours: float


# Fast-changing operational attributes decay faster; foundational architecture attributes decay slowly.
ATTRIBUTE_POLICIES: dict[str, AttributePolicy] = {
    "rate_limit": AttributePolicy(decay_half_life_days=90.0, tie_window_hours=24.0),
    "rate_quota": AttributePolicy(decay_half_life_days=90.0, tie_window_hours=24.0),
    "max_workers": AttributePolicy(decay_half_life_days=120.0, tie_window_hours=24.0),
    "concurrency": AttributePolicy(decay_half_life_days=120.0, tie_window_hours=24.0),
    "owner": AttributePolicy(decay_half_life_days=180.0, tie_window_hours=48.0),
    "sla_tier": AttributePolicy(decay_half_life_days=180.0, tie_window_hours=48.0),
    "token_ttl": AttributePolicy(decay_half_life_days=180.0, tie_window_hours=24.0),
    "database_engine": AttributePolicy(decay_half_life_days=730.0, tie_window_hours=48.0),
    "signing_algorithm": AttributePolicy(decay_half_life_days=730.0, tie_window_hours=48.0),
    "encryption": AttributePolicy(decay_half_life_days=730.0, tie_window_hours=48.0),
    "base_os": AttributePolicy(decay_half_life_days=540.0, tie_window_hours=48.0),
}


def get_attribute_policy(attribute: str, use_per_attribute: bool = True) -> AttributePolicy:
    if use_per_attribute:
        pol = ATTRIBUTE_POLICIES.get(attribute.strip().lower())
        if pol is not None:
            return pol
    return AttributePolicy(
        decay_half_life_days=TIME_DECAY_HALF_LIFE_DAYS,
        tie_window_hours=TIME_TIE_HOURS,
    )
