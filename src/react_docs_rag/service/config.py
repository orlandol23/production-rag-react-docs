"""Service configuration from environment variables, with per-environment defaults.

RAG_ENV selects the profile (dev | prod); any RAG_* variable overrides the profile value.
"""
import os
from dataclasses import dataclass, fields

from ..defaults import CONTEXT_K, LOW_CONFIDENCE, POOL_N, WIDEN_CONTEXT

PIPELINE = {"rerank_enabled": True, "pool_n": POOL_N, "k": CONTEXT_K, "widen_context": WIDEN_CONTEXT,
            "low_confidence": LOW_CONFIDENCE}
PROFILES = {
    "dev": {**PIPELINE, "cache_enabled": False, "cache_size": 0, "expose_traces": True},
    "prod": {**PIPELINE, "cache_enabled": True, "cache_size": 512, "expose_traces": False},
}


@dataclass(frozen=True)
class Settings:
    env: str
    rerank_enabled: bool
    pool_n: int
    k: int
    widen_context: bool
    low_confidence: float
    cache_enabled: bool
    cache_size: int
    expose_traces: bool  # dev returns stage details in the response; prod keeps them in trace files only


def _cast(value: str, kind):
    if kind is bool:
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return kind(value)


def load_settings() -> Settings:
    env = os.environ.get("RAG_ENV", "dev")
    if env not in PROFILES:
        raise ValueError(f"RAG_ENV must be one of {sorted(PROFILES)}, got '{env}'")
    values = dict(PROFILES[env])
    for f in fields(Settings):
        raw = os.environ.get(f"RAG_{f.name.upper()}")
        if raw is not None and f.name != "env":
            values[f.name] = _cast(raw, type(PROFILES[env][f.name]))
    return Settings(env=env, **values)
