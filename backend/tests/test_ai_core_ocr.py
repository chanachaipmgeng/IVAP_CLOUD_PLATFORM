"""Core OCR client and the text_recognition plugin."""

from __future__ import annotations

import numpy as np

from ivap_vision import ai_core_ocr
from worker.custom_logic import evaluate


def test_recognize_frame_returns_empty_when_unconfigured(monkeypatch):
    monkeypatch.setattr(ai_core_ocr, "ocr_configured", lambda: False)
    frame = np.zeros((16, 16, 3), dtype=np.uint8)
    assert ai_core_ocr.recognize_frame(frame) == ""


def test_recognize_frame_returns_empty_when_core_fails(monkeypatch):
    monkeypatch.setattr(ai_core_ocr, "ocr_configured", lambda: True)
    monkeypatch.setattr(ai_core_ocr, "_mgmt_url", lambda: "http://core.test")
    monkeypatch.setattr(ai_core_ocr, "_api_key", lambda: "key")
    monkeypatch.setattr(ai_core_ocr, "_jpeg_base64", lambda frame: "abc")

    class _Boom:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            raise RuntimeError("down")

    monkeypatch.setattr("httpx.Client", lambda *args, **kwargs: _Boom())
    frame = np.zeros((16, 16, 3), dtype=np.uint8)
    assert ai_core_ocr.recognize_frame(frame) == ""


def test_text_recognition_emits_core_text(monkeypatch):
    monkeypatch.setattr(
        "ivap_vision.ai_core_ocr.recognize_frame",
        lambda frame: "PUMP 12",
    )
    frame = np.zeros((24, 32, 3), dtype=np.uint8)
    out = evaluate(
        "text_recognition",
        frame=frame,
        previous_detections=[],
        state={},
        config={"check_interval_seconds": 0},
    )
    assert len(out) == 1
    assert out[0]["text"] == "PUMP 12"
    assert out[0]["event_type"] == "text_recognized"


def test_text_recognition_stays_empty_when_core_returns_nothing(monkeypatch):
    monkeypatch.setattr("ivap_vision.ai_core_ocr.recognize_frame", lambda frame: "")
    frame = np.zeros((24, 32, 3), dtype=np.uint8)
    out = evaluate(
        "text_recognition",
        frame=frame,
        previous_detections=[],
        state={},
        config={"check_interval_seconds": 0},
    )
    assert out == []
