"""Optional cutover clients for shared ai-core-service (gateway / face / vision / registry)."""

from __future__ import annotations

from app.services.ai_core.client import (
    AsyncAiCoreClient,
    get_ai_core_client,
    reset_ai_core_client,
)
from app.services.ai_core.flags import (
    ai_core_enabled,
    ai_core_face_enabled,
    ai_core_mgmt_enabled,
    ai_core_registry_enabled,
    ai_core_vision_enabled,
)
from app.services.ai_core.urls import ai_core_api_key, resolve_ai_core_process_url

__all__ = [
    "AsyncAiCoreClient",
    "ai_core_api_key",
    "ai_core_enabled",
    "ai_core_face_enabled",
    "ai_core_mgmt_enabled",
    "ai_core_registry_enabled",
    "ai_core_vision_enabled",
    "get_ai_core_client",
    "reset_ai_core_client",
    "resolve_ai_core_process_url",
]
