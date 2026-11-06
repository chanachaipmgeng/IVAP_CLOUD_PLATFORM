"""InsightFaceAdapter unit tests with mocked acquire_face (no GPU)."""

from __future__ import annotations

from unittest.mock import MagicMock

import numpy as np

from worker.adapters.insightface_adapter import InsightFaceAdapter


class _FaceNoBatch:
    def predict(self, frame):
        return [{"label": "face"}]


def test_load_and_predict(monkeypatch):
    rec = _FaceNoBatch()
    release = MagicMock()
    monkeypatch.setattr(
        "worker.adapters.insightface_adapter.insightface_bundle_name",
        lambda p: "buffalo_l",
    )
    monkeypatch.setattr(
        "worker.adapters.insightface_adapter.acquire_face",
        lambda device, bundle, det_size: (rec, release),
    )

    adapter = InsightFaceAdapter(
        model_path="/models/buffalo_l",
        device="cpu",
        config={"det_size": [320, 320]},
    )
    adapter.load()
    frame = np.zeros((16, 16, 3), dtype=np.uint8)
    assert adapter.predict(frame)[0]["label"] == "face"
    batch = adapter.predict_batch([frame, frame])
    assert len(batch) == 2
    assert adapter.predict_batch([]) == []


def test_predict_batch_uses_model_batch(monkeypatch):
    rec = MagicMock()
    rec.predict_batch.return_value = [[{"label": "a"}], [{"label": "b"}]]
    monkeypatch.setattr(
        "worker.adapters.insightface_adapter.insightface_bundle_name",
        lambda p: "buffalo_l",
    )
    monkeypatch.setattr(
        "worker.adapters.insightface_adapter.acquire_face",
        lambda *a, **k: (rec, MagicMock()),
    )
    adapter = InsightFaceAdapter(model_path=None, device="cpu", config={})
    adapter._model = rec
    frames = [np.zeros((4, 4, 3), dtype=np.uint8)] * 2
    out = adapter.predict_batch(frames)
    assert out[1][0]["label"] == "b"
    rec.predict_batch.assert_called_once()
