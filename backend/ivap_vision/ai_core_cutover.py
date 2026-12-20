"""Fail-closed helpers for IVAP ai-core cutover.

When a core process URL + API key are set, local InsightFace / YOLO / train
stay off unless ``AI_CORE_DIRECT_FALLBACK=true`` (local-dev only).
"""

from __future__ import annotations

import os


def _truthy(raw: str | None) -> bool:
    return (raw or "").strip().lower() in {"1", "true", "yes", "on"}


def _attr_or_env(name: str) -> str:
    env_val = (os.environ.get(name) or "").strip()
    if env_val:
        return env_val
    try:
        from worker.config import get_worker_settings

        s = get_worker_settings()
        val = getattr(s, name, None)
        if val is not None and str(val).strip() != "":
            return str(val).strip()
    except Exception:  # noqa: BLE001
        pass
    try:
        from app.core.config import get_settings

        s = get_settings()
        val = getattr(s, name, None)
        if val is not None and str(val).strip() != "":
            return str(val).strip()
    except Exception:  # noqa: BLE001
        pass
    return (os.environ.get(name) or "").strip()


def ai_core_direct_fallback() -> bool:
    return _truthy(_attr_or_env("AI_CORE_DIRECT_FALLBACK"))


def ai_core_train_requested() -> bool:
    """Train handoff is on unless explicitly disabled for local-dev."""
    raw = _attr_or_env("AI_CORE_TRAIN")
    if raw == "":
        return True
    return _truthy(raw)
