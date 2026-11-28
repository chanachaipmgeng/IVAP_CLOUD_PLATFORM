"""AI_CORE_MGMT_URL resolves process bases when per-process URLs are empty."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-unit-tests-32chars")
os.environ.setdefault("RATELIMIT_STORAGE_URI", "memory://")

from app.core.config import get_settings
from app.services import ai_core_face, ai_core_registry
from app.services.ai_core.client import reset_ai_core_client
from app.services.ai_core.flags import (
    ai_core_enabled,
    ai_core_face_enabled,
    ai_core_mgmt_enabled,
    ai_core_registry_enabled,
    ai_core_vision_enabled,
)
from ivap_vision.ai_core_urls import resolve_ai_core_process_url
from ivap_vision import ai_core_vision


@pytest.fixture(autouse=True)
def _reset(monkeypatch: pytest.MonkeyPatch):
    reset_ai_core_client()
    ai_core_face.reset_ai_core_face_client()
    ai_core_vision.reset_ai_core_vision_client()
    ai_core_registry.reset_ai_core_registry_client()
    for key in (
        "AI_CORE_URL",
        "AI_CORE_FACE_URL",
        "AI_CORE_VISION_URL",
        "AI_CORE_REGISTRY_URL",
        "AI_CORE_MGMT_URL",
        "AI_CORE_API_KEY",
    ):
        monkeypatch.setenv(key, "")
    get_settings.cache_clear()
    yield
    reset_ai_core_client()
    ai_core_face.reset_ai_core_face_client()
    ai_core_vision.reset_ai_core_vision_client()
    ai_core_registry.reset_ai_core_registry_client()
    get_settings.cache_clear()


def test_mgmt_disabled_by_default():
    assert ai_core_mgmt_enabled() is False
    assert resolve_ai_core_process_url("gateway") == ""
    assert ai_core_enabled() is False


def test_mgmt_derives_all_process_urls(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AI_CORE_MGMT_URL", "http://127.0.0.1:8093")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    get_settings.cache_clear()
    assert ai_core_mgmt_enabled() is True
    assert resolve_ai_core_process_url("gateway") == (
        "http://127.0.0.1:8093/v1/core/gateway"
    )
    assert resolve_ai_core_process_url("face") == "http://127.0.0.1:8093/v1/core/face"
    assert resolve_ai_core_process_url("vision") == (
        "http://127.0.0.1:8093/v1/core/vision"
    )
    assert resolve_ai_core_process_url("registry") == (
        "http://127.0.0.1:8093/v1/core/registry"
    )
    assert ai_core_enabled() is True
    assert ai_core_face_enabled() is True
    assert ai_core_vision_enabled() is True
    assert ai_core_registry_enabled() is True
    assert ai_core_face.ai_core_face_enabled() is True
    assert ai_core_vision.ai_core_vision_enabled() is True
    assert ai_core_registry.ai_core_registry_enabled() is True


def test_explicit_url_wins_over_mgmt(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AI_CORE_MGMT_URL", "http://127.0.0.1:8093")
    monkeypatch.setenv("AI_CORE_FACE_URL", "http://127.0.0.1:8089")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    get_settings.cache_clear()
    assert resolve_ai_core_process_url("face") == "http://127.0.0.1:8089"
    assert resolve_ai_core_process_url("vision") == (
        "http://127.0.0.1:8093/v1/core/vision"
    )


def test_mgmt_requires_api_key(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AI_CORE_MGMT_URL", "http://127.0.0.1:8093")
    get_settings.cache_clear()
    assert ai_core_mgmt_enabled() is False
    assert resolve_ai_core_process_url("gateway").endswith("/v1/core/gateway")
    assert ai_core_enabled() is False
