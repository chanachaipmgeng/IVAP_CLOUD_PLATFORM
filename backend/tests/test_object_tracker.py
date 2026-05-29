"""Tests for the worker bbox overlay tracker + metadata builder.

These are pure-Python (no GPU / Redis / DB) and verify the smooth-overlay
metadata path: stable track ids across frames, EMA smoothing of boxes, and the
normalized JSON payload streamed to the browser.
"""

from __future__ import annotations

import pytest

from worker.object_tracker import (
    ObjectTracker,
    build_detection_metadata,
    classify_detection,
)


def _det(bbox, label="person", conf=0.9, **extra):
    d = {"bbox": bbox, "label": label, "confidence": conf}
    d.update(extra)
    return d


def test_tracker_assigns_stable_id_across_frames():
    tracker = ObjectTracker(smoothing=1.0)  # no smoothing → exact targets
    t1 = tracker.update([_det([100, 100, 200, 200])])
    assert len(t1) == 1
    id1 = t1[0]["id"]

    # Slight movement — should match the same track (IoU high).
    t2 = tracker.update([_det([110, 105, 210, 205])])
    assert len(t2) == 1
    assert t2[0]["id"] == id1, "moving object should keep its track id"


def test_tracker_new_object_gets_new_id():
    tracker = ObjectTracker()
    t1 = tracker.update([_det([0, 0, 50, 50])])
    # A far-away box has no IoU overlap → new track.
    t2 = tracker.update([_det([0, 0, 50, 50]), _det([400, 400, 460, 460])])
    ids = {b["id"] for b in t2}
    assert t1[0]["id"] in ids
    assert len(ids) == 2


def test_tracker_drops_stale_tracks_after_max_age():
    tracker = ObjectTracker(max_age=2)
    tracker.update([_det([0, 0, 50, 50])])
    # Object disappears; after >max_age empty updates the track is gone.
    for _ in range(4):
        out = tracker.update([])
    assert out == []


def test_tracker_smooths_box_toward_target():
    tracker = ObjectTracker(smoothing=0.5)
    tracker.update([_det([0, 0, 100, 100])])
    # Move the box so it still overlaps (IoU >= threshold) → matches the same
    # track; the smoothed box should ease ~halfway toward the new target.
    out = tracker.update([_det([40, 0, 140, 100])])
    assert len(out) == 1
    x1 = out[0]["bbox"][0]
    assert 10 < x1 < 30, f"EMA should ease toward target, got x1={x1}"


def test_classify_detection_face_colors():
    kind_known, color_known = classify_detection(
        {"label": "face:Alice", "matched_user": "Alice"}
    )
    assert kind_known == "face_known"
    assert color_known.lower() == "#22c55e"

    kind_unknown, color_unknown = classify_detection({"label": "face:Unknown"})
    assert kind_unknown == "face_unknown"
    assert color_unknown.lower() == "#ef4444"


def test_classify_detection_object_override_bgr():
    kind, color = classify_detection(
        {"label": "helmet", "_override_bgr": (0, 0, 255)}
    )
    assert kind == "object"
    # BGR (0,0,255) → RGB red.
    assert color.lower() == "#ff0000"


def test_build_metadata_normalizes_boxes():
    tracker = ObjectTracker(smoothing=1.0)
    tracks = tracker.update([_det([160, 120, 480, 360], conf=0.8)])
    payload = build_detection_metadata(tracks, 640, 480, timestamp=123.0)
    assert payload["w"] == 640
    assert payload["h"] == 480
    assert payload["baked"] is False
    assert len(payload["boxes"]) == 1
    box = payload["boxes"][0]
    assert box["x"] == pytest.approx(0.25, abs=1e-3)
    assert box["y"] == pytest.approx(0.25, abs=1e-3)
    assert box["w"] == pytest.approx(0.5, abs=1e-3)
    assert box["h"] == pytest.approx(0.5, abs=1e-3)
    assert box["conf"] == pytest.approx(0.8, abs=1e-3)
    assert "id" in box and "color" in box


def test_build_metadata_handles_empty_frame_size():
    payload = build_detection_metadata([], 0, 0, timestamp=1.0)
    assert payload["boxes"] == []
