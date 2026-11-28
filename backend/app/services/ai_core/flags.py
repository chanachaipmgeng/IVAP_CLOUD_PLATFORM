"""Feature flags: AI core cutover requires resolved URL + API key (both set)."""

from __future__ import annotations

from app.services.ai_core.urls import ai_core_api_key, resolve_ai_core_process_url


def ai_core_enabled() -> bool:
    """Phase 1 LLM gateway (``AI_CORE_URL`` or via ``AI_CORE_MGMT_URL``)."""
    return bool(resolve_ai_core_process_url("gateway") and ai_core_api_key())


def ai_core_face_enabled() -> bool:
    """Face-inference — independent of LLM URL."""
    return bool(resolve_ai_core_process_url("face") and ai_core_api_key())


def ai_core_vision_enabled() -> bool:
    """Vision-inference — independent of LLM / face URL."""
    return bool(resolve_ai_core_process_url("vision") and ai_core_api_key())


def ai_core_registry_enabled() -> bool:
    """Model-registry dual-write — independent of LLM / face / vision URL."""
    return bool(resolve_ai_core_process_url("registry") and ai_core_api_key())


def ai_core_mgmt_enabled() -> bool:
    """True when the management BFF base is configured (with API key)."""
    from app.core.config import get_settings

    return bool((get_settings().AI_CORE_MGMT_URL or "").strip() and ai_core_api_key())
