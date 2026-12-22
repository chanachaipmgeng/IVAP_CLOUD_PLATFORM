"""AI core vision cutover for IVAP YOLO detect (mocked :8090)."""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-unit-tests-32chars")
os.environ.setdefault("RATELIMIT_STORAGE_URI", "memory://")

from ivap_vision import ai_core_vision
from ivap_vision.models.yolo_detector import YOLODetector


@pytest.fixture(autouse=True)
def _reset(monkeypatch: pytest.MonkeyPatch):
    ai_core_vision.reset_ai_core_vision_client()
    monkeypatch.setenv("AI_CORE_VISION_URL", "")
    monkeypatch.setenv("AI_CORE_MGMT_URL", "")
    monkeypatch.setenv("AI_CORE_API_KEY", "")
    yield
    ai_core_vision.reset_ai_core_vision_client()


def test_flag_off_by_default():
    assert ai_core_vision.ai_core_vision_enabled() is False


def test_flag_requires_both(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AI_CORE_VISION_URL", "http://127.0.0.1:8090")
    monkeypatch.setenv("AI_CORE_API_KEY", "")
    assert ai_core_vision.ai_core_vision_enabled() is False

    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    assert ai_core_vision.ai_core_vision_enabled() is True


def test_predict_uses_remote_when_flagged(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AI_CORE_VISION_URL", "http://127.0.0.1:8090")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")

    det = YOLODetector(model_path="yolov8n.pt", device="cpu")
    # Avoid requiring Ultralytics load for remote path
    det._model = MagicMock()

    remote_dets = [
        {
            "bbox": [1.0, 2.0, 3.0, 4.0],
            "confidence": 0.9,
            "label": "person",
            "class_id": 0,
        }
    ]
    with patch.object(
        ai_core_vision,
        "vision_detect",
        return_value={
            "width": 10,
            "height": 10,
            "modelId": "yolov8n",
            "detections": remote_dets,
        },
    ):
        with patch.object(ai_core_vision, "ai_core_vision_enabled", return_value=True):
            with patch.object(det, "_encode_jpeg", return_value=b"jpeg"):
                # _try_remote imports from ivap_vision.ai_core_vision — patch there
                with patch(
                    "ivap_vision.ai_core_vision.vision_detect",
                    return_value={
                        "width": 10,
                        "height": 10,
                        "modelId": "yolov8n",
                        "detections": remote_dets,
                    },
                ):
                    with patch(
                        "ivap_vision.ai_core_vision.ai_core_vision_enabled",
                        return_value=True,
                    ):
                        frame = np.zeros((32, 32, 3), dtype=np.uint8)
                        out = det.predict(frame, conf=0.4)
    assert out == remote_dets
    det._model.predict.assert_not_called()
    det._model.track.assert_not_called()


def test_tracking_skips_remote(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AI_CORE_VISION_URL", "http://127.0.0.1:8090")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")

    det = YOLODetector(model_path="yolov8n.pt", device="cpu")
    det.enable_tracking("bytetrack.yaml")

    box = MagicMock()
    box.xyxy = [MagicMock(cpu=lambda: MagicMock(numpy=lambda: np.array([0, 0, 5, 5])))]
    box.conf = [MagicMock(cpu=lambda: MagicMock(numpy=lambda: np.array(0.88)))]
    box.cls = [MagicMock(cpu=lambda: MagicMock(numpy=lambda: np.array(0)))]
    box.id = None
    # make len(boxes) work
    boxes = MagicMock()
    boxes.__len__ = lambda self: 1
    boxes.xyxy = box.xyxy
    boxes.conf = box.conf
    boxes.cls = box.cls
    boxes.id = None

    result = MagicMock()
    result.boxes = boxes
    result.names = {0: "person"}

    model = MagicMock()
    model.track.return_value = [result]
    det._model = model

    remote = MagicMock(return_value={"detections": []})
    with patch("ivap_vision.ai_core_vision.vision_detect", remote):
        with patch(
            "ivap_vision.ai_core_vision.ai_core_vision_enabled", return_value=True
        ):
            frame = np.zeros((16, 16, 3), dtype=np.uint8)
            out = det.predict(frame)

    assert len(out) == 1
    assert out[0]["label"] == "person"
    remote.assert_not_called()
    model.track.assert_called_once()


def test_predict_fails_closed_when_remote_none(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AI_CORE_VISION_URL", "http://127.0.0.1:8090")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    monkeypatch.setenv("AI_CORE_DIRECT_FALLBACK", "false")

    det = YOLODetector(model_path="yolov8n.pt", device="cpu")
    model = MagicMock()
    det._model = model

    with patch("ivap_vision.ai_core_vision.ai_core_vision_enabled", return_value=True):
        with patch("ivap_vision.ai_core_vision.vision_detect", return_value=None):
            with patch.object(det, "_encode_jpeg", return_value=b"jpeg"):
                frame = np.zeros((16, 16, 3), dtype=np.uint8)
                out = det.predict(frame)

    assert out == []
    model.predict.assert_not_called()


def test_predict_falls_back_when_direct_fallback_opted_in(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("AI_CORE_VISION_URL", "http://127.0.0.1:8090")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    monkeypatch.setenv("AI_CORE_DIRECT_FALLBACK", "true")

    det = YOLODetector(model_path="yolov8n.pt", device="cpu")

    boxes = MagicMock()
    boxes.__len__ = lambda self: 1
    boxes.xyxy = [
        MagicMock(cpu=lambda: MagicMock(numpy=lambda: np.array([1, 1, 8, 8])))
    ]
    boxes.conf = [MagicMock(cpu=lambda: MagicMock(numpy=lambda: np.array(0.77)))]
    boxes.cls = [MagicMock(cpu=lambda: MagicMock(numpy=lambda: np.array(2)))]
    boxes.id = None

    result = MagicMock()
    result.boxes = boxes
    result.names = {2: "car"}

    model = MagicMock()
    model.predict.return_value = [result]
    det._model = model

    with patch("ivap_vision.ai_core_vision.ai_core_vision_enabled", return_value=True):
        with patch("ivap_vision.ai_core_vision.vision_detect", return_value=None):
            with patch.object(det, "_encode_jpeg", return_value=b"jpeg"):
                frame = np.zeros((16, 16, 3), dtype=np.uint8)
                out = det.predict(frame)

    assert len(out) == 1
    assert out[0]["label"] == "car"
    assert out[0]["class_id"] == 2
    model.predict.assert_called_once()
