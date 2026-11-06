"""Unit tests for pipeline_runner pure control-flow helpers (Phase F3).

No models / GPU / video — just the ai_config-driven decision helpers and the
motion gate (tiny numpy frames). Gives the worker hot-loop logic CI coverage.
"""

import numpy as np

from worker import pipeline_runner as pr


def test_bbox_overlay_enabled_default_and_explicit():
    assert pr._bbox_overlay_enabled({}) is True
    assert pr._bbox_overlay_enabled({"bbox_overlay": True}) is True
    assert pr._bbox_overlay_enabled({"bbox_overlay": False}) is False


def test_stream_jpeg_quality_default_clamp_and_invalid():
    assert pr._stream_jpeg_quality({}) == 72
    assert pr._stream_jpeg_quality({"stream_jpeg_quality": 80}) == 80
    assert pr._stream_jpeg_quality({"stream_jpeg_quality": 10}) == 50  # clamp low
    assert pr._stream_jpeg_quality({"stream_jpeg_quality": 999}) == 95  # clamp high
    assert pr._stream_jpeg_quality({"stream_jpeg_quality": "bad"}) == 72  # invalid


def test_event_media_flags():
    assert pr._event_media_flags({}) == (True, True)
    assert pr._event_media_flags({"event_media": {}}) == (True, True)
    assert pr._event_media_flags(
        {"event_media": {"record_snapshot": False, "record_clip": True}}
    ) == (False, True)
    assert pr._event_media_flags({"event_media": {"record_clip": False}}) == (
        True,
        False,
    )


def test_motion_gate_skips_only_on_low_motion_when_enabled():
    a = np.zeros((90, 160, 3), dtype=np.uint8)
    b = np.zeros((90, 160, 3), dtype=np.uint8)
    bright = np.full((90, 160, 3), 255, dtype=np.uint8)

    # Disabled → never skip.
    skip, gray = pr._motion_gate_should_skip_cascade({}, None, a)
    assert skip is False and gray is not None

    # Enabled but no previous frame → can't decide → don't skip.
    skip, prev = pr._motion_gate_should_skip_cascade(
        {"motion_skip_inference": True}, None, a
    )
    assert skip is False

    # Enabled + identical frame (mean abs diff 0 < threshold) → skip inference.
    skip, _ = pr._motion_gate_should_skip_cascade(
        {"motion_skip_inference": True}, prev, b
    )
    assert skip is True

    # Enabled + very different frame → motion present → don't skip.
    skip, _ = pr._motion_gate_should_skip_cascade(
        {"motion_skip_inference": True}, prev, bright
    )
    assert skip is False
