"""AI core face cutover for IVAP enroll extract (mocked :8089)."""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

# Required Settings fields before importing app.core.config consumers.
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-unit-tests-32chars")
os.environ.setdefault("RATELIMIT_STORAGE_URI", "memory://")

from app.core.config import get_settings
from app.services import ai_core_face, embedding_service


@pytest.fixture(autouse=True)
def _reset(monkeypatch: pytest.MonkeyPatch):
    ai_core_face.reset_ai_core_face_client()
    monkeypatch.setenv("AI_CORE_FACE_URL", "")
    monkeypatch.setenv("AI_CORE_MGMT_URL", "")
    monkeypatch.setenv("AI_CORE_API_KEY", "")
    get_settings.cache_clear()
    yield
    ai_core_face.reset_ai_core_face_client()
    get_settings.cache_clear()


def _unit512(seed: float = 0.15) -> list[float]:
    arr = np.full(512, seed, dtype=np.float64)
    return (arr / np.linalg.norm(arr)).tolist()


def test_flag_off_by_default():
    assert ai_core_face.ai_core_face_enabled() is False


def test_flag_requires_both(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AI_CORE_FACE_URL", "http://127.0.0.1:8089")
    monkeypatch.setenv("AI_CORE_API_KEY", "")
    get_settings.cache_clear()
    assert ai_core_face.ai_core_face_enabled() is False

    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    get_settings.cache_clear()
    assert ai_core_face.ai_core_face_enabled() is True


def test_extract_embedding_via_ai_core(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AI_CORE_FACE_URL", "http://127.0.0.1:8089")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    get_settings.cache_clear()

    emb = _unit512()
    with patch.object(
        ai_core_face,
        "face_embed",
        return_value={
            "faces": [
                {"embedding": emb, "bbox": {"x": 0, "y": 0, "width": 10, "height": 10}}
            ]
        },
    ):
        # embedding_service imports helpers by name inside the function
        with patch(
            "app.services.ai_core_face.face_embed",
            return_value={
                "faces": [
                    {
                        "embedding": emb,
                        "bbox": {"x": 0, "y": 0, "width": 10, "height": 10},
                    }
                ]
            },
        ):
            with patch(
                "app.services.ai_core_face.ai_core_face_enabled", return_value=True
            ):
                out = embedding_service.extract_embedding(b"\xff\xd8fake")
    assert out is not None
    assert len(out) == 512


def test_extract_fails_closed_when_remote_none(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AI_CORE_FACE_URL", "http://127.0.0.1:8089")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    monkeypatch.setenv("AI_CORE_DIRECT_FALLBACK", "false")
    get_settings.cache_clear()

    fake_rec = MagicMock()
    fake_rec.get_embedding.return_value = np.asarray(_unit512(0.3), dtype=np.float32)

    with patch("app.services.ai_core_face.ai_core_face_enabled", return_value=True):
        with patch("app.services.ai_core_face.face_embed", return_value=None):
            with patch.object(embedding_service, "_recognizer", return_value=fake_rec):
                out = embedding_service.extract_embedding(b"abc")
    assert out is None
    fake_rec.get_embedding.assert_not_called()


def test_extract_falls_back_when_direct_fallback_opted_in(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("AI_CORE_FACE_URL", "http://127.0.0.1:8089")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    monkeypatch.setenv("AI_CORE_DIRECT_FALLBACK", "true")
    get_settings.cache_clear()

    fake_rec = MagicMock()
    fake_rec.get_embedding.return_value = np.asarray(_unit512(0.3), dtype=np.float32)

    with patch("app.services.ai_core_face.ai_core_face_enabled", return_value=True):
        with patch("app.services.ai_core_face.face_embed", return_value=None):
            with patch.object(embedding_service, "_recognizer", return_value=fake_rec):
                with patch.object(
                    embedding_service,
                    "_bgr_frame",
                    return_value=np.zeros((64, 64, 3), dtype=np.uint8),
                ):
                    out = embedding_service.extract_embedding(b"abc")
    assert out is not None
    assert len(out) == 512
    fake_rec.get_embedding.assert_called_once()
