"""YOLODetectionAdapter unit tests with mocked model_cache (no GPU)."""

from __future__ import annotations

from unittest.mock import MagicMock

import numpy as np
import pytest

from worker.adapters.yolo_detection_adapter import YOLODetectionAdapter


@pytest.mark.parametrize(
    "value,expected",
    [
        (True, "bytetrack.yaml"),
        ("off", None),
        ("none", None),
        ("bytetrack", "bytetrack.yaml"),
        ("botsort", "botsort.yaml"),
        ("custom.yaml", "custom.yaml"),
        ("weird", "bytetrack.yaml"),
        (123, None),
    ],
)
def test_resolve_tracker_yaml(value, expected):
    assert YOLODetectionAdapter._resolve_tracker_yaml(value) == expected


def test_load_predict_batch(monkeypatch):
    det = MagicMock()
    det.enable_tracking = MagicMock()
    det.predict.return_value = [{"label": "person"}]
    det.predict_batch.return_value = [[{"label": "person"}], []]
    release = MagicMock()

    monkeypatch.setattr(
        "worker.adapters.yolo_detection_adapter.resolve_model_path",
        lambda p: "/models/resolved.pt",
    )
    monkeypatch.setattr(
        "worker.adapters.yolo_detection_adapter.acquire_yolo",
        lambda device, path: (det, release),
    )

    adapter = YOLODetectionAdapter(
        model_path="/models/x.pt",
        device="cpu",
        config={
            "tracker": "bytetrack",
            "confidence_threshold": 0.4,
            "nms_threshold": 0.5,
        },
    )
    adapter.load()
    det.enable_tracking.assert_called_once_with("bytetrack.yaml")
    adapter.load()  # idempotent
    frame = np.zeros((8, 8, 3), dtype=np.uint8)
    assert adapter.predict(frame)[0]["label"] == "person"
    det.predict.assert_called()
    out = adapter.predict_batch([frame, frame])
    assert len(out) == 2
    assert adapter.predict_batch([]) == []
