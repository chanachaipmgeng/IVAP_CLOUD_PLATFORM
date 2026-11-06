"""Playground shares WORKER_DEVICE with face cache; InsightFace lock is per-instance."""

from __future__ import annotations

from unittest.mock import MagicMock

import numpy as np

from worker.config import WorkerSettings
from worker.model_cache import ThreadSafeFaceWrapper
from worker.playground_runner import _infer_device, run_playground_inference_sync


def test_infer_device_reads_worker_device(monkeypatch):
    monkeypatch.setattr(
        "worker.playground_runner.get_worker_settings",
        lambda: WorkerSettings(
            DATABASE_URL="sqlite:///./_unused.db", WORKER_DEVICE="cuda:0"
        ),
    )
    assert _infer_device() == "cuda:0"


def test_playground_face_acquires_with_worker_device(monkeypatch, tmp_path):
    captured: dict = {}

    class _FakeRec:
        def predict(self, frame):
            return [{"bbox": [1, 2, 3, 4], "confidence": 0.9, "label": "face"}]

    def fake_acquire(device, bundle, det_size=(640, 640)):
        captured["device"] = device
        captured["bundle"] = bundle
        captured["det_size"] = det_size
        return _FakeRec(), (lambda: None)

    monkeypatch.setattr(
        "worker.playground_runner.get_worker_settings",
        lambda: WorkerSettings(
            DATABASE_URL="sqlite:///./_unused.db", WORKER_DEVICE="cuda:0"
        ),
    )
    monkeypatch.setattr("worker.playground_runner.acquire_face", fake_acquire)
    monkeypatch.setattr(
        "worker.playground_runner.insightface_bundle_name",
        lambda _p: "buffalo_l",
    )
    monkeypatch.setenv("PLAYGROUND_DIR", str(tmp_path))

    import cv2

    # Tiny valid JPEG
    ok, buf = cv2.imencode(".jpg", np.zeros((32, 32, 3), dtype=np.uint8))
    assert ok
    image_bytes = buf.tobytes()

    monkeypatch.setattr(
        "worker.utils.draw_bounding_boxes",
        lambda frame, dets: frame,
    )

    result = run_playground_inference_sync(
        image_bytes,
        "insightface",
        0.5,
        None,
        company_id=None,
    )

    assert captured["device"] == "cuda:0"
    assert captured["bundle"] == "buffalo_l"
    assert result["demo_mode"] is False
    assert len(result["detections"]) == 1


def test_thread_safe_face_wrapper_locks_are_per_instance():
    inner_a = MagicMock()
    inner_a.predict.return_value = []
    inner_b = MagicMock()
    inner_b.predict.return_value = []

    wrap_a = ThreadSafeFaceWrapper(inner_a)
    wrap_b = ThreadSafeFaceWrapper(inner_b)

    assert wrap_a._infer_lock is not wrap_b._infer_lock

    wrap_a.predict(np.zeros((8, 8, 3), dtype=np.uint8))
    wrap_b.predict(np.zeros((8, 8, 3), dtype=np.uint8))
    inner_a.predict.assert_called_once()
    inner_b.predict.assert_called_once()


def test_thread_safe_face_wrapper_predict_holds_own_lock():
    inner = MagicMock()
    wrap = ThreadSafeFaceWrapper(inner)

    held = {"ok": False}

    def _predict(_frame):
        # Must already own the wrapper lock while calling through
        held["ok"] = wrap._infer_lock.locked()
        return []

    inner.predict.side_effect = _predict
    wrap.predict(np.zeros((4, 4, 3), dtype=np.uint8))
    assert held["ok"] is True
