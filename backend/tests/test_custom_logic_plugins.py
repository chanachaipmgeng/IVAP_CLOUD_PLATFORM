"""Evaluate the custom_logic plugins that run from detections and frame stats."""

from __future__ import annotations

import numpy as np
import pytest

from worker.custom_logic import evaluate


def _frame(value: int = 40) -> np.ndarray:
    return np.full((64, 64, 3), value, dtype=np.uint8)


def test_absence_from_post_fires_after_empty_zone(monkeypatch: pytest.MonkeyPatch):
    clock = {"now": 100.0}
    monkeypatch.setattr(
        "worker.custom_logic.builtin.time.monotonic", lambda: clock["now"]
    )
    state: dict = {}
    cfg = {
        "polygon": [[0, 0], [60, 0], [60, 60], [0, 60]],
        "min_seconds": 5,
    }
    assert (
        evaluate(
            "absence_from_post",
            frame=_frame(),
            previous_detections=[],
            state=state,
            config=cfg,
        )
        == []
    )
    clock["now"] = 106.0
    out = evaluate(
        "absence_from_post",
        frame=_frame(),
        previous_detections=[],
        state=state,
        config=cfg,
    )
    assert len(out) == 1
    assert out[0]["label"] == "absence_from_post"


def test_prolonged_stillness_and_left_object(monkeypatch: pytest.MonkeyPatch):
    clock = {"now": 10.0}
    monkeypatch.setattr(
        "worker.custom_logic.builtin.time.monotonic", lambda: clock["now"]
    )
    person = {"bbox": [10, 10, 20, 30], "label": "person", "track_id": 1}
    bag = {"bbox": [30, 30, 40, 42], "label": "backpack", "track_id": 2}
    still_state: dict = {}
    left_state: dict = {}
    evaluate(
        "prolonged_stillness",
        frame=_frame(),
        previous_detections=[person],
        state=still_state,
        config={"min_seconds": 4},
    )
    evaluate(
        "left_object",
        frame=_frame(),
        previous_detections=[bag],
        state=left_state,
        config={"min_seconds": 4},
    )
    clock["now"] = 15.0
    still = evaluate(
        "prolonged_stillness",
        frame=_frame(),
        previous_detections=[person],
        state=still_state,
        config={"min_seconds": 4},
    )
    left = evaluate(
        "left_object",
        frame=_frame(),
        previous_detections=[bag],
        state=left_state,
        config={"min_seconds": 4},
    )
    assert still[0]["label"] == "prolonged_stillness"
    assert left[0]["label"] == "left_object"


def test_people_count_change_and_collision():
    state: dict = {}
    one = [{"bbox": [1, 1, 8, 8], "label": "person"}]
    many = one + [{"bbox": [20, 20, 28, 28], "label": "person"}] * 5
    assert (
        evaluate(
            "people_count_change",
            frame=_frame(),
            previous_detections=one,
            state=state,
            config={"threshold": 3},
        )
        == []
    )
    changed = evaluate(
        "people_count_change",
        frame=_frame(),
        previous_detections=many,
        state=state,
        config={"threshold": 3},
    )
    assert changed[0]["delta"] == 5

    close = [
        {"bbox": [10, 10, 30, 40], "label": "person"},
        {"bbox": [28, 12, 50, 36], "label": "truck"},
    ]
    hit = evaluate(
        "warehouse_collision",
        frame=_frame(),
        previous_detections=close,
        state={},
        config={"min_distance_pixels": 40},
    )
    assert hit[0]["label"] == "warehouse_collision"
    far = evaluate(
        "human_vehicle_anticollision",
        frame=_frame(),
        previous_detections=[
            {"bbox": [0, 0, 10, 10], "label": "person"},
            {"bbox": [50, 50, 60, 60], "label": "car"},
        ],
        state={},
        config={"min_distance_pixels": 10},
    )
    assert far == []


def test_ship_rules_and_frame_stats():
    cfg_line = {"line": [[32, 0], [32, 64]]}
    state: dict = {}
    boat_a = {"bbox": [4, 20, 16, 36], "label": "boat", "track_id": 9}
    boat_b = {"bbox": [40, 20, 52, 36], "label": "boat", "track_id": 9}
    assert (
        evaluate(
            "ship_crossing_line",
            frame=_frame(),
            previous_detections=[boat_a],
            state=state,
            config=cfg_line,
        )
        == []
    )
    crossed = evaluate(
        "ship_crossing_line",
        frame=_frame(),
        previous_detections=[boat_b],
        state=state,
        config=cfg_line,
    )
    assert crossed[0]["label"] == "ship_crossing_line"

    outside = evaluate(
        "ship_deviation",
        frame=_frame(),
        previous_detections=[{"bbox": [50, 50, 60, 60], "label": "boat"}],
        state={},
        config={"polygon": [[0, 0], [20, 0], [20, 20], [0, 20]]},
    )
    assert outside[0]["label"] == "ship_deviation"

    dark = evaluate(
        "abnormal_video", frame=_frame(0), previous_detections=[], state={}, config={}
    )
    assert dark[0]["reason"] == "dark"

    move_state: dict = {}
    evaluate(
        "camera_movement",
        frame=_frame(10),
        previous_detections=[],
        state=move_state,
        config={"diff_threshold": 10},
    )
    moved = evaluate(
        "camera_movement",
        frame=_frame(80),
        previous_detections=[],
        state=move_state,
        config={"diff_threshold": 10},
    )
    assert moved[0]["label"] == "camera_movement"


def test_escalator_reverse_ignores_expected_direction():
    cfg = {"line": [[32, 0], [32, 64]], "expected_direction": "in"}
    state: dict = {}
    evaluate(
        "escalator_reverse",
        frame=_frame(),
        previous_detections=[
            {"bbox": [40, 20, 52, 36], "label": "person", "track_id": 3}
        ],
        state=state,
        config=cfg,
    )
    # Moving left across x=32 is the opposite side change from the people_counting "in" test,
    # which starts on the left. Either crossing that is not the expected direction alerts.
    reverse = evaluate(
        "escalator_reverse",
        frame=_frame(),
        previous_detections=[
            {"bbox": [10, 20, 22, 36], "label": "person", "track_id": 3}
        ],
        state=state,
        config=cfg,
    )
    forward_state: dict = {}
    evaluate(
        "escalator_reverse",
        frame=_frame(),
        previous_detections=[
            {"bbox": [10, 20, 22, 36], "label": "person", "track_id": 4}
        ],
        state=forward_state,
        config=cfg,
    )
    forward = evaluate(
        "escalator_reverse",
        frame=_frame(),
        previous_detections=[
            {"bbox": [40, 20, 52, 36], "label": "person", "track_id": 4}
        ],
        state=forward_state,
        config=cfg,
    )
    assert len(reverse) + len(forward) == 1
    alert = (reverse or forward)[0]
    assert alert["label"] == "escalator_reverse"
    assert alert["direction"] != "in"
