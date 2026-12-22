"""Live CCTV face predict maps core embed bbox/embedding."""

from __future__ import annotations

import os
from unittest.mock import patch

import numpy as np

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-unit-tests-32chars")
os.environ.setdefault("RATELIMIT_STORAGE_URI", "memory://")

from ivap_vision.ai_core_face import map_embed_faces
from ivap_vision.models.face_recognizer import FaceRecognizer


def _unit512(seed: float = 0.2) -> list[float]:
    arr = np.full(512, seed, dtype=np.float64)
    return (arr / np.linalg.norm(arr)).tolist()


def test_map_embed_faces_converts_xywh_to_xyxy() -> None:
    mapped = map_embed_faces(
        {
            "faces": [
                {
                    "bbox": {
                        "x": 10,
                        "y": 20,
                        "width": 30,
                        "height": 40,
                        "score": 0.91,
                    },
                    "embedding": _unit512(),
                    "score": 0.91,
                }
            ]
        }
    )
    assert mapped[0]["bbox"] == [10.0, 20.0, 40.0, 60.0]
    assert mapped[0]["label"] == "face"
    assert len(mapped[0]["embedding"]) == 512


def test_predict_uses_core_embed_without_local_model(monkeypatch) -> None:
    monkeypatch.setenv("AI_CORE_FACE_URL", "http://127.0.0.1:8089")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    rec = FaceRecognizer(device="cpu")
    rec._app = None
    frame = np.zeros((32, 32, 3), dtype=np.uint8)
    payload = {
        "faces": [
            {
                "bbox": {"x": 1, "y": 2, "width": 8, "height": 9, "score": 0.88},
                "embedding": _unit512(0.4),
                "score": 0.88,
            }
        ]
    }
    with patch.object(rec, "_encode_jpeg", return_value=b"jpeg"):
        with patch("ivap_vision.ai_core_face.face_embed", return_value=payload):
            with patch(
                "ivap_vision.ai_core_face.ai_core_face_enabled", return_value=True
            ):
                out = rec.predict(frame)
    assert len(out) == 1
    assert out[0]["bbox"] == [1.0, 2.0, 9.0, 11.0]
    assert len(out[0]["embedding"]) == 512


def test_predict_fails_closed_when_core_embed_misses(monkeypatch) -> None:
    monkeypatch.setenv("AI_CORE_FACE_URL", "http://127.0.0.1:8089")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    monkeypatch.setenv("AI_CORE_DIRECT_FALLBACK", "false")
    rec = FaceRecognizer(device="cpu")
    rec._app = None
    frame = np.zeros((16, 16, 3), dtype=np.uint8)
    with patch.object(rec, "_encode_jpeg", return_value=b"jpeg"):
        with patch("ivap_vision.ai_core_face.face_embed", return_value=None):
            with patch(
                "ivap_vision.ai_core_face.ai_core_face_enabled", return_value=True
            ):
                out = rec.predict(frame)
    assert out == []
