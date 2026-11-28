"""Resolve AI-core process URLs (explicit env or management BFF).

Products may set per-process bases (``AI_CORE_URL``, ``AI_CORE_FACE_URL``, …) or a
single ``AI_CORE_MGMT_URL`` pointing at ai-core ``apps/mgmt`` (:8093). Explicit
process URLs always win. Importable from worker / ``ivap_vision`` without the
FastAPI app package.
"""

from __future__ import annotations

import os
from typing import Literal

ProcessId = Literal["gateway", "face", "vision", "registry"]

_EXPLICIT_ENV: dict[ProcessId, str] = {
    "gateway": "AI_CORE_URL",
    "face": "AI_CORE_FACE_URL",
    "vision": "AI_CORE_VISION_URL",
    "registry": "AI_CORE_REGISTRY_URL",
}


def _attr_or_env(name: str) -> str:
    """Read a setting from worker settings, app settings, or raw env."""
    try:
        from worker.config import get_worker_settings

        s = get_worker_settings()
        val = (getattr(s, name, "") or "").strip()
        if val:
            return val
    except Exception:  # noqa: BLE001
        pass
    try:
        from app.core.config import get_settings

        s = get_settings()
        val = (getattr(s, name, "") or "").strip()
        if val:
            return val
    except Exception:  # noqa: BLE001
        pass
    return (os.environ.get(name) or "").strip()


def resolve_ai_core_process_url(
    process: ProcessId,
    explicit: str | None = None,
) -> str:
    """Return the HTTP base for a core process (no trailing slash)."""
    if explicit is None:
        explicit = _attr_or_env(_EXPLICIT_ENV[process])
    value = (explicit or "").strip().rstrip("/")
    if value:
        return value
    mgmt = _attr_or_env("AI_CORE_MGMT_URL").rstrip("/")
    if not mgmt:
        return ""
    return f"{mgmt}/v1/core/{process}"


def ai_core_api_key() -> str:
    return _attr_or_env("AI_CORE_API_KEY")
