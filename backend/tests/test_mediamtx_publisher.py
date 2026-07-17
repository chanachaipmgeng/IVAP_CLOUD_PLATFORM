"""Unit tests for the MediaMTX publisher's pure logic (Phase C4).

No ffmpeg / GPU / models required — exercises env-driven config, encoder
selection, and the not-running guards. Gives the worker some CI coverage that
doesn't depend on insightface.
"""

import numpy as np
import pytest

from worker import mediamtx_publisher as mp


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in (
        "ENABLE_MEDIAMTX_PUBLISH",
        "MEDIAMTX_RTSP_URL",
        "MEDIAMTX_ENCODER",
    ):
        monkeypatch.delenv(key, raising=False)
    yield


def test_is_publish_enabled_flag(monkeypatch):
    assert mp.is_publish_enabled() is False
    monkeypatch.setenv("ENABLE_MEDIAMTX_PUBLISH", "1")
    assert mp.is_publish_enabled() is True
    monkeypatch.setenv("ENABLE_MEDIAMTX_PUBLISH", "0")
    assert mp.is_publish_enabled() is False


def test_rtsp_base_default_and_override(monkeypatch):
    assert mp._rtsp_base() == "rtsp://mediamtx:8554"
    monkeypatch.setenv("MEDIAMTX_RTSP_URL", "rtsp://host:9000/")
    # Trailing slash stripped so f"{base}/{id}" stays well-formed.
    assert mp._rtsp_base() == "rtsp://host:9000"


def test_select_encoder_explicit_override(monkeypatch):
    monkeypatch.setenv("MEDIAMTX_ENCODER", "h264_nvenc")
    assert mp._select_encoder() == "h264_nvenc"
    monkeypatch.setenv("MEDIAMTX_ENCODER", "libx264")
    assert mp._select_encoder() == "libx264"


def test_select_encoder_auto_falls_back_without_ffmpeg(monkeypatch):
    monkeypatch.setenv("MEDIAMTX_ENCODER", "auto")
    monkeypatch.setattr(mp.shutil, "which", lambda _name: None)
    assert mp._select_encoder() == "libx264"


def test_publisher_not_running_guards(monkeypatch):
    pub = mp.MediaMTXPublisher("pipe-1", width=64, height=48, fps=10.0)
    assert pub.is_running is False
    # write_frame must no-op (return False) when the ffmpeg process isn't up.
    frame = np.zeros((48, 64, 3), dtype=np.uint8)
    assert pub.write_frame(frame) is False


def test_start_noop_when_publish_disabled(monkeypatch):
    # Flag off → start() returns False without spawning ffmpeg.
    monkeypatch.setenv("ENABLE_MEDIAMTX_PUBLISH", "0")
    pub = mp.MediaMTXPublisher("pipe-1", width=64, height=48)
    assert pub.start() is False
    assert pub.is_running is False
