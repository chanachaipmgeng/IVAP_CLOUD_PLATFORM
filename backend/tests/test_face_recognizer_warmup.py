"""InsightFace load primes CUDA via a dummy frame (no real model download)."""

from unittest.mock import MagicMock, patch

import numpy as np

from worker.models.face_recognizer import FaceRecognizer


def test_face_recognizer_load_runs_dummy_infer():
    fake_app = MagicMock()
    fake_app.get.return_value = []

    fake_face_analysis = MagicMock(return_value=fake_app)
    fake_insightface = MagicMock()
    fake_insightface.app.FaceAnalysis = fake_face_analysis

    with patch.dict(
        "sys.modules",
        {
            "insightface": fake_insightface,
            "insightface.app": fake_insightface.app,
        },
    ):
        rec = FaceRecognizer(model_path="buffalo_l", det_size=(320, 240), device="cpu")
        rec.load()

    fake_face_analysis.assert_called_once()
    fake_app.prepare.assert_called_once_with(ctx_id=-1, det_size=(320, 240))
    fake_app.get.assert_called_once()
    frame = fake_app.get.call_args.args[0]
    assert isinstance(frame, np.ndarray)
    assert frame.shape == (240, 320, 3)
    assert frame.dtype == np.uint8
