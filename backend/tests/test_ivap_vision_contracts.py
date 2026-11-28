"""Contracts for the extracted ivap_vision library."""

from __future__ import annotations

import numpy as np

from ivap_vision.jobs import job_version, job_version_supported
from ivap_vision.models.face_recognizer import (
    FACE_MATCH_THRESHOLD,
    FaceRecognizer,
    passes_enrollment_quality,
)


def test_enrollment_quality_size_and_score():
    assert passes_enrollment_quality([0, 0, 100, 100], 0.9) is True
    assert passes_enrollment_quality([0, 0, 40, 100], 0.9) is False
    assert passes_enrollment_quality([0, 0, 100, 100], 0.4) is False


def test_get_embedding_rejects_small_face(monkeypatch):
    monkeypatch.setenv("INFERENCE_BACKEND", "local")

    class _TinyFace:
        bbox = np.array([1.0, 2.0, 3.0, 4.0])
        det_score = 0.9
        embedding = np.ones(4, dtype=np.float32)

    class _App:
        def get(self, img, max_num=0):
            return [_TinyFace()]

    recognizer = FaceRecognizer()
    recognizer._app = _App()
    assert recognizer.get_embedding(np.zeros((8, 8, 3), dtype=np.uint8)) is None


def test_compare_faces_default_matches_stream_threshold():
    assert FACE_MATCH_THRESHOLD == 0.6
    assert FaceRecognizer.compare_faces.__defaults__ == (0.6,)
    same = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    matched, score = FaceRecognizer.compare_faces(FaceRecognizer(), same, same)
    assert matched is True
    assert score == 1.0


def test_missing_job_version_is_current():
    assert job_version({"action": "start"}) == 1
    assert job_version_supported({"action": "train", "job_id": "abc"}) is True
    assert job_version_supported({"version": 2, "action": "train"}) is False


def test_camera_preview_does_not_import_pipeline_prime():
    from pathlib import Path

    source = (
        Path(__file__).resolve().parents[1] / "worker" / "camera_preview_runner.py"
    ).read_text(encoding="utf-8")
    assert "_sync_open_capture_prime" not in source
    assert "open_capture_prime" in source
