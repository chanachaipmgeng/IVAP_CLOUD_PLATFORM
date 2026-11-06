"""InferenceBatcher — local path with fake models (no GPU / Triton)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from worker.inference_batcher import InferenceBatcher


class _FakeModel:
    def predict_batch(self, frames, conf=None, iou=None):
        return [[{"label": "obj", "confidence": 0.9}] for _ in frames]


@pytest.mark.asyncio
async def test_batcher_enqueue_resolves(monkeypatch):
    monkeypatch.setenv("INFERENCE_MAX_BATCH_SIZE", "2")
    monkeypatch.setenv("INFERENCE_BATCH_WAIT_SECONDS", "0.01")
    # Reload constants picked at import — patch module attrs instead
    import worker.inference_batcher as ib

    monkeypatch.setattr(ib, "MAX_BATCH_SIZE", 2)
    monkeypatch.setattr(ib, "MAX_WAIT_SECONDS", 0.01)

    metrics = MagicMock()
    metrics.ai_inference_batch_size.labels.return_value.observe = MagicMock()
    metrics.ai_inference_duration.labels.return_value.observe = MagicMock()
    metrics.record_detections = MagicMock()
    metrics.ai_inference_errors.labels.return_value.inc = MagicMock()
    monkeypatch.setattr(ib, "worker_metrics", metrics)
    monkeypatch.setattr(ib.triton_client, "is_triton_enabled", lambda: False)

    batcher = InferenceBatcher()
    frame = np.zeros((4, 4, 3), dtype=np.uint8)
    model = _FakeModel()

    # Bypass YOLODetector isinstance check → generic predict_batch path
    with patch.object(ib, "YOLODetector", type("NoYOLO", (), {})):
        with patch.object(ib, "FaceRecognizer", type("NoFace", (), {})):
            result = await batcher.enqueue_frame(
                "algo1", frame, model, {"confidence": 0.5}, {}, 1
            )
    assert result[0]["label"] == "obj"
    assert result[0]["algorithm_code"] == "algo1"
    batcher.stop()


@pytest.mark.asyncio
async def test_batcher_error_sets_exception(monkeypatch):
    import worker.inference_batcher as ib

    monkeypatch.setattr(ib, "MAX_BATCH_SIZE", 1)
    monkeypatch.setattr(ib, "MAX_WAIT_SECONDS", 0.005)
    metrics = MagicMock()
    metrics.ai_inference_batch_size.labels.return_value.observe = MagicMock()
    metrics.ai_inference_duration.labels.return_value.observe = MagicMock()
    metrics.record_detections = MagicMock()
    metrics.ai_inference_errors.labels.return_value.inc = MagicMock()
    monkeypatch.setattr(ib, "worker_metrics", metrics)
    monkeypatch.setattr(ib.triton_client, "is_triton_enabled", lambda: False)

    class _Boom:
        def predict_batch(self, frames):
            raise RuntimeError("infer-fail")

    batcher = InferenceBatcher()
    frame = np.zeros((2, 2, 3), dtype=np.uint8)
    with patch.object(ib, "YOLODetector", type("NoYOLO", (), {})):
        with patch.object(ib, "FaceRecognizer", type("NoFace", (), {})):
            with pytest.raises(RuntimeError, match="infer-fail"):
                await batcher.enqueue_frame("algo-err", frame, _Boom(), {}, {}, 0)
    metrics.ai_inference_errors.labels.assert_called()
    batcher.stop()
