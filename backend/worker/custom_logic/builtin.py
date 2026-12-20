"""Phase 3.3 — Built-in ``custom_logic`` plug-ins.

This file imports every shipping plug-in so the import side-effects register
them with :data:`CUSTOM_LOGIC_REGISTRY`. Adding a new plug-in is as simple as
creating a new ``code = …`` block here (or a new file imported below).
"""

from __future__ import annotations

import time
from typing import Any

import numpy as np

from .base import register_custom_logic

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _bbox_center(bbox: list[float]) -> tuple[float, float]:
    """Return centroid (cx, cy) of an ``[x1, y1, x2, y2]`` bbox."""
    if not bbox or len(bbox) < 4:
        return (0.0, 0.0)
    x1, y1, x2, y2 = (float(v) for v in bbox[:4])
    return ((x1 + x2) * 0.5, (y1 + y2) * 0.5)


def _bbox_area(bbox: list[float]) -> float:
    if not bbox or len(bbox) < 4:
        return 0.0
    x1, y1, x2, y2 = (float(v) for v in bbox[:4])
    return max(0.0, (x2 - x1)) * max(0.0, (y2 - y1))


def _point_in_polygon(x: float, y: float, polygon: list[list[float]]) -> bool:
    """Ray-casting algorithm. ``polygon`` is a list of [x, y] vertices."""
    inside = False
    n = len(polygon)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = polygon[i][0], polygon[i][1]
        xj, yj = polygon[j][0], polygon[j][1]
        if ((yi > y) != (yj > y)) and (
            x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-9) + xi
        ):
            inside = not inside
        j = i
    return inside


def _segments_cross(
    a1: tuple[float, float],
    a2: tuple[float, float],
    b1: tuple[float, float],
    b2: tuple[float, float],
) -> bool:
    """Return True if segment A1A2 crosses B1B2 (proper or improper)."""

    def ccw(p, q, r) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    d1 = ccw(b1, b2, a1)
    d2 = ccw(b1, b2, a2)
    d3 = ccw(a1, a2, b1)
    d4 = ccw(a1, a2, b2)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


def _track_key(det: dict[str, Any]) -> str:
    """Build a stable per-object key. Prefers track_id, falls back to label+bbox-center hash."""
    tid = det.get("track_id")
    if tid is not None:
        return f"t:{tid}"
    cx, cy = _bbox_center(det.get("bbox", []))
    return f"l:{det.get('label', '?')}:{int(cx) // 32}:{int(cy) // 32}"


# ---------------------------------------------------------------------------
# Plug-ins
# ---------------------------------------------------------------------------


@register_custom_logic(
    "line_crossing",
    label="Line crossing",
    description="Trigger when a tracked object crosses a configured polyline.",
    config_schema={
        "type": "object",
        "properties": {
            "line": {
                "type": "array",
                "description": "Polyline as [[x, y], ...] in pixel coordinates (>=2 vertices).",
                "items": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 2,
                    "maxItems": 2,
                },
                "minItems": 2,
            },
        },
        "required": ["line"],
    },
)
def line_crossing(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    line = config.get("line") or []
    if len(line) < 2:
        return []
    last: dict[str, tuple[float, float]] = state.setdefault("last_centers", {})
    triggered: list[dict[str, Any]] = []
    for det in previous:
        key = _track_key(det)
        cur = _bbox_center(det.get("bbox", []))
        prev = last.get(key)
        last[key] = cur
        if prev is None:
            continue
        # Walk every consecutive segment of the polyline.
        for i in range(len(line) - 1):
            a = (float(line[i][0]), float(line[i][1]))
            b = (float(line[i + 1][0]), float(line[i + 1][1]))
            if _segments_cross(prev, cur, a, b):
                triggered.append(
                    {
                        **det,
                        "label": "line_crossing",
                        "algorithm_code": "line_crossing",
                    },
                )
                break
    return triggered


@register_custom_logic(
    "loitering",
    label="Loitering",
    description="Trigger when a tracked object stays inside a polygon for > N seconds.",
    requires_tracker=True,
    config_schema={
        "type": "object",
        "properties": {
            "polygon": {
                "type": "array",
                "items": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 2,
                    "maxItems": 2,
                },
                "minItems": 3,
            },
            "min_seconds": {"type": "number", "minimum": 1, "default": 10},
            "labels": {
                "type": "array",
                "items": {"type": "string"},
                "default": ["person"],
            },
        },
        "required": ["polygon"],
    },
)
def loitering(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    polygon = config.get("polygon") or []
    if len(polygon) < 3:
        return []
    min_seconds = float(config.get("min_seconds", 10))
    target_labels = {str(s).lower() for s in (config.get("labels") or ["person"])}
    entered_at: dict[str, float] = state.setdefault("loiter_entered_at", {})
    alerted: set[str] = state.setdefault("loiter_alerted", set())
    triggered: list[dict[str, Any]] = []
    now = time.monotonic()
    seen_keys: set[str] = set()
    for det in previous:
        if str(det.get("label", "")).lower() not in target_labels and target_labels:
            continue
        key = _track_key(det)
        seen_keys.add(key)
        cx, cy = _bbox_center(det.get("bbox", []))
        if not _point_in_polygon(cx, cy, polygon):
            entered_at.pop(key, None)
            alerted.discard(key)
            continue
        start = entered_at.get(key)
        if start is None:
            entered_at[key] = now
            continue
        if (now - start) >= min_seconds and key not in alerted:
            alerted.add(key)
            triggered.append(
                {
                    **det,
                    "label": "loitering",
                    "algorithm_code": "loitering",
                    "dwell_seconds": now - start,
                },
            )
    # Forget objects that disappeared from the scene.
    for stale in list(entered_at.keys()):
        if stale not in seen_keys:
            entered_at.pop(stale, None)
            alerted.discard(stale)
    return triggered


@register_custom_logic(
    "dwell_time",
    label="Dwell time",
    description="Annotate each detection with how long it has been visible (seconds).",
    requires_tracker=True,
)
def dwell_time(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    seen_at: dict[str, float] = state.setdefault("dwell_seen_at", {})
    min_seconds = float(config.get("min_seconds", 0))
    out: list[dict[str, Any]] = []
    now = time.monotonic()
    for det in previous:
        key = _track_key(det)
        start = seen_at.setdefault(key, now)
        dwell = now - start
        if dwell < min_seconds:
            continue
        out.append(
            {
                **det,
                "label": "dwell_time",
                "algorithm_code": "dwell_time",
                "dwell_seconds": dwell,
            },
        )
    return out


@register_custom_logic(
    "crowd_count_zone",
    label="Crowd count (zone)",
    description="Trigger when ≥ N targets are inside a polygon zone.",
    config_schema={
        "type": "object",
        "properties": {
            "polygon": {
                "type": "array",
                "items": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 2,
                    "maxItems": 2,
                },
                "minItems": 3,
            },
            "min_count": {"type": "integer", "minimum": 1, "default": 5},
            "labels": {
                "type": "array",
                "items": {"type": "string"},
                "default": ["person"],
            },
        },
        "required": ["polygon"],
    },
)
def crowd_count_zone(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    polygon = config.get("polygon") or []
    if len(polygon) < 3:
        return []
    min_count = int(config.get("min_count", 5))
    target_labels = {str(s).lower() for s in (config.get("labels") or ["person"])}
    inside: list[dict[str, Any]] = []
    for det in previous:
        if target_labels and str(det.get("label", "")).lower() not in target_labels:
            continue
        cx, cy = _bbox_center(det.get("bbox", []))
        if _point_in_polygon(cx, cy, polygon):
            inside.append(det)
    if len(inside) < min_count:
        return []
    # Synthesize a single alert detection sized to the bounding box of the
    # cluster so it can be drawn on the frame.
    xs1 = [det.get("bbox", [0, 0, 0, 0])[0] for det in inside]
    ys1 = [det.get("bbox", [0, 0, 0, 0])[1] for det in inside]
    xs2 = [det.get("bbox", [0, 0, 0, 0])[2] for det in inside]
    ys2 = [det.get("bbox", [0, 0, 0, 0])[3] for det in inside]
    bbox = [min(xs1), min(ys1), max(xs2), max(ys2)]
    return [
        {
            "bbox": bbox,
            "confidence": 1.0,
            "label": "crowd_count_zone",
            "algorithm_code": "crowd_count_zone",
            "crowd_count": len(inside),
        },
    ]


def _line_side(point: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    """Signed side of ``point`` relative to segment A→B. Positive is left of travel."""
    return (b[0] - a[0]) * (point[1] - a[1]) - (b[1] - a[1]) * (point[0] - a[0])


@register_custom_logic(
    "people_counting",
    label="People counting",
    description="Count tracked people crossing a line and keep in/out totals.",
    requires_tracker=True,
    config_schema={
        "type": "object",
        "properties": {
            "line": {
                "type": "array",
                "description": "Polyline as [[x, y], ...] in pixel coordinates (>=2 vertices).",
                "items": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 2,
                    "maxItems": 2,
                },
                "minItems": 2,
            },
            "labels": {
                "type": "array",
                "items": {"type": "string"},
                "default": ["person"],
            },
        },
        "required": ["line"],
    },
)
def people_counting(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    line = config.get("line") or []
    if len(line) < 2:
        return []
    target_labels = {str(s).lower() for s in (config.get("labels") or ["person"])}
    last: dict[str, tuple[float, float]] = state.setdefault("last_centers", {})
    state.setdefault("count_in", 0)
    state.setdefault("count_out", 0)
    state["count_total"] = int(state["count_in"]) + int(state["count_out"])
    crossed_now: list[dict[str, Any]] = []
    for det in previous:
        if target_labels and str(det.get("label", "")).lower() not in target_labels:
            continue
        key = _track_key(det)
        cur = _bbox_center(det.get("bbox", []))
        prev = last.get(key)
        last[key] = cur
        if prev is None:
            continue
        hit: tuple[tuple[float, float], tuple[float, float]] | None = None
        for i in range(len(line) - 1):
            a = (float(line[i][0]), float(line[i][1]))
            b = (float(line[i + 1][0]), float(line[i + 1][1]))
            if _segments_cross(prev, cur, a, b):
                hit = (a, b)
                break
        if hit is None:
            continue
        side_prev = _line_side(prev, hit[0], hit[1])
        side_cur = _line_side(cur, hit[0], hit[1])
        direction = "in" if side_cur >= 0 and side_prev < 0 else "out"
        if direction == "in":
            state["count_in"] = int(state.get("count_in", 0)) + 1
        else:
            state["count_out"] = int(state.get("count_out", 0)) + 1
        state["count_total"] = int(state["count_in"]) + int(state["count_out"])
        crossed_now.append({**det, "direction": direction})
    if not crossed_now:
        return []
    count_in = int(state.get("count_in", 0))
    count_out = int(state.get("count_out", 0))
    first = crossed_now[0]
    return [
        {
            "bbox": first.get("bbox") or [0, 0, 0, 0],
            "confidence": float(first.get("confidence") or 1.0),
            "label": "people_counting",
            "algorithm_code": "people_counting",
            "count_in": count_in,
            "count_out": count_out,
            "count_total": count_in + count_out,
            "direction": first.get("direction"),
            "track_id": first.get("track_id"),
        },
    ]


@register_custom_logic(
    "smoking_identity",
    label="Smoking identity",
    description="After face matching, attach the nearest matched person to each smoking detection.",
)
def smoking_identity(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    """No-op during cascade. Face names exist only after matching, so the worker associates later."""
    return []


_VEHICLE_LABELS = frozenset({"car", "truck", "bus", "motorcycle", "bicycle"})
_BOAT_LABELS = frozenset({"boat", "ship"})
_LEFT_OBJECT_LABELS = frozenset({"suitcase", "backpack", "handbag", "bag"})

_POLYGON_PROP = {
    "type": "array",
    "items": {
        "type": "array",
        "items": {"type": "number"},
        "minItems": 2,
        "maxItems": 2,
    },
    "minItems": 3,
}
_LINE_PROP = {
    "type": "array",
    "items": {
        "type": "array",
        "items": {"type": "number"},
        "minItems": 2,
        "maxItems": 2,
    },
    "minItems": 2,
}


def _label_set(config: dict[str, Any], default: list[str]) -> set[str]:
    raw = config.get("labels")
    values = raw if isinstance(raw, list) and raw else default
    return {str(item).lower() for item in values}


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return float(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5)


def _gray_sample(frame: np.ndarray) -> np.ndarray:
    if frame.ndim == 3:
        gray = frame.mean(axis=2)
    else:
        gray = frame.astype(np.float32)
    return gray[::8, ::8].astype(np.float32)


def _proximity_alerts(
    previous: list[dict[str, Any]],
    config: dict[str, Any],
    *,
    algorithm_code: str,
) -> list[dict[str, Any]]:
    min_distance = float(config.get("min_distance_pixels", 100))
    person_labels = _label_set(config, ["person"])
    vehicle_labels = _label_set(
        {"labels": config.get("vehicle_labels")},
        sorted(_VEHICLE_LABELS),
    )
    people = [
        det
        for det in previous
        if str(det.get("label", "")).lower() in person_labels
    ]
    vehicles = [
        det
        for det in previous
        if str(det.get("label", "")).lower() in vehicle_labels
    ]
    triggered: list[dict[str, Any]] = []
    for person in people:
        p_center = _bbox_center(person.get("bbox", []))
        nearest = None
        nearest_dist = None
        for vehicle in vehicles:
            dist = _distance(p_center, _bbox_center(vehicle.get("bbox", [])))
            if nearest_dist is None or dist < nearest_dist:
                nearest = vehicle
                nearest_dist = dist
        if nearest is None or nearest_dist is None or nearest_dist > min_distance:
            continue
        triggered.append(
            {
                **person,
                "label": algorithm_code,
                "algorithm_code": algorithm_code,
                "distance_pixels": nearest_dist,
                "vehicle_label": nearest.get("label"),
                "vehicle_bbox": nearest.get("bbox"),
            }
        )
    return triggered


@register_custom_logic(
    "absence_from_post",
    label="Absence from post",
    description="Trigger when a polygon post stays empty of people for N seconds.",
    config_schema={
        "type": "object",
        "properties": {
            "polygon": _POLYGON_PROP,
            "min_seconds": {"type": "number", "minimum": 1, "default": 10},
            "labels": {
                "type": "array",
                "items": {"type": "string"},
                "default": ["person"],
            },
        },
        "required": ["polygon"],
    },
)
def absence_from_post(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    polygon = config.get("polygon") or []
    if len(polygon) < 3:
        return []
    min_seconds = float(config.get("min_seconds", 10))
    labels = _label_set(config, ["person"])
    occupied = False
    for det in previous:
        if str(det.get("label", "")).lower() not in labels:
            continue
        cx, cy = _bbox_center(det.get("bbox", []))
        if _point_in_polygon(cx, cy, polygon):
            occupied = True
            break
    now = time.monotonic()
    if occupied:
        state.pop("absence_since", None)
        state.pop("absence_alerted", None)
        return []
    started = state.get("absence_since")
    if started is None:
        state["absence_since"] = now
        return []
    if (now - float(started)) < min_seconds or state.get("absence_alerted"):
        return []
    state["absence_alerted"] = True
    return [
        {
            "bbox": [0, 0, 1, 1],
            "confidence": 1.0,
            "label": "absence_from_post",
            "algorithm_code": "absence_from_post",
            "absent_seconds": now - float(started),
        }
    ]


@register_custom_logic(
    "prolonged_stillness",
    label="Prolonged stillness",
    description="Trigger when a tracked person stays nearly still for N seconds.",
    requires_tracker=True,
    config_schema={
        "type": "object",
        "properties": {
            "min_seconds": {"type": "number", "minimum": 1, "default": 10},
            "max_move_pixels": {"type": "number", "minimum": 1, "default": 12},
            "labels": {
                "type": "array",
                "items": {"type": "string"},
                "default": ["person"],
            },
        },
    },
)
def prolonged_stillness(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    min_seconds = float(config.get("min_seconds", config.get("duration_seconds", 10)))
    max_move = float(config.get("max_move_pixels", 12))
    labels = _label_set(config, ["person"])
    anchors: dict[str, tuple[float, float]] = state.setdefault("still_anchor", {})
    since: dict[str, float] = state.setdefault("still_since", {})
    alerted: set[str] = state.setdefault("still_alerted", set())
    now = time.monotonic()
    seen: set[str] = set()
    triggered: list[dict[str, Any]] = []
    for det in previous:
        if str(det.get("label", "")).lower() not in labels:
            continue
        key = _track_key(det)
        seen.add(key)
        center = _bbox_center(det.get("bbox", []))
        anchor = anchors.get(key)
        if anchor is None or _distance(anchor, center) > max_move:
            anchors[key] = center
            since[key] = now
            alerted.discard(key)
            continue
        if (now - since.get(key, now)) >= min_seconds and key not in alerted:
            alerted.add(key)
            triggered.append(
                {
                    **det,
                    "label": "prolonged_stillness",
                    "algorithm_code": "prolonged_stillness",
                    "still_seconds": now - since[key],
                }
            )
    for stale in list(anchors):
        if stale not in seen:
            anchors.pop(stale, None)
            since.pop(stale, None)
            alerted.discard(stale)
    return triggered


@register_custom_logic(
    "escalator_reverse",
    label="Escalator reverse",
    description="Trigger when a person crosses a line opposite the expected direction.",
    requires_tracker=True,
    config_schema={
        "type": "object",
        "properties": {
            "line": _LINE_PROP,
            "expected_direction": {
                "type": "string",
                "enum": ["in", "out"],
                "default": "in",
            },
            "labels": {
                "type": "array",
                "items": {"type": "string"},
                "default": ["person"],
            },
        },
        "required": ["line"],
    },
)
def escalator_reverse(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    line = config.get("line") or []
    if len(line) < 2:
        return []
    expected = str(config.get("expected_direction") or "in").lower()
    if expected not in {"in", "out"}:
        expected = "in"
    labels = _label_set(config, ["person"])
    last: dict[str, tuple[float, float]] = state.setdefault("escalator_last", {})
    triggered: list[dict[str, Any]] = []
    for det in previous:
        if str(det.get("label", "")).lower() not in labels:
            continue
        key = _track_key(det)
        cur = _bbox_center(det.get("bbox", []))
        prev = last.get(key)
        last[key] = cur
        if prev is None:
            continue
        hit = None
        for i in range(len(line) - 1):
            a = (float(line[i][0]), float(line[i][1]))
            b = (float(line[i + 1][0]), float(line[i + 1][1]))
            if _segments_cross(prev, cur, a, b):
                hit = (a, b)
                break
        if hit is None:
            continue
        side_prev = _line_side(prev, hit[0], hit[1])
        side_cur = _line_side(cur, hit[0], hit[1])
        direction = "in" if side_cur >= 0 and side_prev < 0 else "out"
        if direction == expected:
            continue
        triggered.append(
            {
                **det,
                "label": "escalator_reverse",
                "algorithm_code": "escalator_reverse",
                "direction": direction,
            }
        )
    return triggered


@register_custom_logic(
    "people_count_change",
    label="People count change",
    description="Trigger when the person count changes by at least the threshold.",
    config_schema={
        "type": "object",
        "properties": {
            "threshold": {"type": "integer", "minimum": 1, "default": 5},
            "labels": {
                "type": "array",
                "items": {"type": "string"},
                "default": ["person"],
            },
        },
    },
)
def people_count_change(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    threshold = int(config.get("threshold", 5))
    labels = _label_set(config, ["person"])
    count = sum(
        1 for det in previous if str(det.get("label", "")).lower() in labels
    )
    previous_count = state.get("people_count")
    state["people_count"] = count
    if previous_count is None:
        return []
    delta = count - int(previous_count)
    if abs(delta) < threshold:
        return []
    return [
        {
            "bbox": [0, 0, 1, 1],
            "confidence": 1.0,
            "label": "people_count_change",
            "algorithm_code": "people_count_change",
            "count": count,
            "previous_count": int(previous_count),
            "delta": delta,
        }
    ]


@register_custom_logic(
    "left_object",
    label="Left object",
    description="Trigger when an unattended object stays still for N seconds.",
    requires_tracker=True,
    config_schema={
        "type": "object",
        "properties": {
            "min_seconds": {"type": "number", "minimum": 1, "default": 15},
            "max_move_pixels": {"type": "number", "minimum": 1, "default": 16},
            "labels": {
                "type": "array",
                "items": {"type": "string"},
                "default": sorted(_LEFT_OBJECT_LABELS),
            },
        },
    },
)
def left_object(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    min_seconds = float(config.get("min_seconds", config.get("duration_seconds", 15)))
    max_move = float(config.get("max_move_pixels", 16))
    labels = _label_set(config, sorted(_LEFT_OBJECT_LABELS))
    anchors: dict[str, tuple[float, float]] = state.setdefault("left_anchor", {})
    since: dict[str, float] = state.setdefault("left_since", {})
    alerted: set[str] = state.setdefault("left_alerted", set())
    now = time.monotonic()
    seen: set[str] = set()
    triggered: list[dict[str, Any]] = []
    for det in previous:
        if str(det.get("label", "")).lower() not in labels:
            continue
        key = _track_key(det)
        seen.add(key)
        center = _bbox_center(det.get("bbox", []))
        anchor = anchors.get(key)
        if anchor is None or _distance(anchor, center) > max_move:
            anchors[key] = center
            since[key] = now
            alerted.discard(key)
            continue
        if (now - since.get(key, now)) >= min_seconds and key not in alerted:
            alerted.add(key)
            triggered.append(
                {
                    **det,
                    "label": "left_object",
                    "algorithm_code": "left_object",
                    "still_seconds": now - since[key],
                }
            )
    for stale in list(anchors):
        if stale not in seen:
            anchors.pop(stale, None)
            since.pop(stale, None)
            alerted.discard(stale)
    return triggered


@register_custom_logic(
    "abnormal_video",
    label="Abnormal video",
    description="Trigger when the frame is nearly black or frozen.",
    config_schema={
        "type": "object",
        "properties": {
            "dark_mean": {"type": "number", "minimum": 0, "default": 12},
            "freeze_diff": {"type": "number", "minimum": 0, "default": 1.5},
        },
    },
)
def abnormal_video(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    sample = _gray_sample(frame)
    mean = float(sample.mean()) if sample.size else 0.0
    dark_mean = float(config.get("dark_mean", 12))
    freeze_diff = float(config.get("freeze_diff", 1.5))
    prev = state.get("abnormal_prev")
    state["abnormal_prev"] = sample
    reason = None
    if mean <= dark_mean:
        reason = "dark"
    elif prev is not None and prev.shape == sample.shape:
        if float(np.mean(np.abs(sample - prev))) <= freeze_diff:
            reason = "frozen"
    if reason is None:
        state.pop("abnormal_alerted", None)
        return []
    if state.get("abnormal_alerted") == reason:
        return []
    state["abnormal_alerted"] = reason
    height, width = frame.shape[:2]
    return [
        {
            "bbox": [0, 0, int(width), int(height)],
            "confidence": 1.0,
            "label": "abnormal_video",
            "algorithm_code": "abnormal_video",
            "reason": reason,
            "frame_mean": mean,
        }
    ]


@register_custom_logic(
    "camera_movement",
    label="Camera movement",
    description="Trigger when consecutive frames differ enough to suggest the camera moved.",
    config_schema={
        "type": "object",
        "properties": {
            "diff_threshold": {"type": "number", "minimum": 1, "default": 18},
        },
    },
)
def camera_movement(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    sample = _gray_sample(frame)
    prev = state.get("camera_prev")
    state["camera_prev"] = sample
    if prev is None or prev.shape != sample.shape:
        return []
    diff = float(np.mean(np.abs(sample - prev)))
    threshold = float(
        config.get("diff_threshold", config.get("threshold_pixels", 18))
    )
    if diff < threshold:
        return []
    height, width = frame.shape[:2]
    return [
        {
            "bbox": [0, 0, int(width), int(height)],
            "confidence": 1.0,
            "label": "camera_movement",
            "algorithm_code": "camera_movement",
            "frame_diff": diff,
        }
    ]


@register_custom_logic(
    "warehouse_collision",
    label="Warehouse collision",
    description="Trigger when a person and a vehicle are closer than the safe distance.",
    config_schema={
        "type": "object",
        "properties": {
            "min_distance_pixels": {"type": "integer", "minimum": 10, "default": 100},
            "labels": {
                "type": "array",
                "items": {"type": "string"},
                "default": ["person"],
            },
            "vehicle_labels": {
                "type": "array",
                "items": {"type": "string"},
                "default": sorted(_VEHICLE_LABELS),
            },
        },
    },
)
def warehouse_collision(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    return _proximity_alerts(previous, config, algorithm_code="warehouse_collision")


@register_custom_logic(
    "human_vehicle_anticollision",
    label="Human vehicle anti-collision",
    description="Trigger when a person and a vehicle are closer than the safe distance.",
    config_schema={
        "type": "object",
        "properties": {
            "min_distance_pixels": {"type": "integer", "minimum": 10, "default": 100},
            "labels": {
                "type": "array",
                "items": {"type": "string"},
                "default": ["person"],
            },
            "vehicle_labels": {
                "type": "array",
                "items": {"type": "string"},
                "default": sorted(_VEHICLE_LABELS),
            },
        },
    },
)
def human_vehicle_anticollision(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    return _proximity_alerts(
        previous, config, algorithm_code="human_vehicle_anticollision"
    )


@register_custom_logic(
    "ship_crossing_line",
    label="Ship crossing line",
    description="Trigger when a tracked boat crosses a configured line.",
    requires_tracker=True,
    config_schema={
        "type": "object",
        "properties": {
            "line": _LINE_PROP,
            "labels": {
                "type": "array",
                "items": {"type": "string"},
                "default": sorted(_BOAT_LABELS),
            },
        },
        "required": ["line"],
    },
)
def ship_crossing_line(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    line = config.get("line") or []
    if len(line) < 2:
        return []
    labels = _label_set(config, sorted(_BOAT_LABELS))
    last: dict[str, tuple[float, float]] = state.setdefault("ship_last", {})
    triggered: list[dict[str, Any]] = []
    for det in previous:
        if str(det.get("label", "")).lower() not in labels:
            continue
        key = _track_key(det)
        cur = _bbox_center(det.get("bbox", []))
        prev = last.get(key)
        last[key] = cur
        if prev is None:
            continue
        for i in range(len(line) - 1):
            a = (float(line[i][0]), float(line[i][1]))
            b = (float(line[i + 1][0]), float(line[i + 1][1]))
            if _segments_cross(prev, cur, a, b):
                triggered.append(
                    {
                        **det,
                        "label": "ship_crossing_line",
                        "algorithm_code": "ship_crossing_line",
                    }
                )
                break
    return triggered


@register_custom_logic(
    "ship_deviation",
    label="Ship deviation",
    description="Trigger when a boat center leaves the allowed polygon.",
    config_schema={
        "type": "object",
        "properties": {
            "polygon": _POLYGON_PROP,
            "labels": {
                "type": "array",
                "items": {"type": "string"},
                "default": sorted(_BOAT_LABELS),
            },
        },
        "required": ["polygon"],
    },
)
def ship_deviation(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    polygon = config.get("polygon") or []
    if len(polygon) < 3:
        return []
    labels = _label_set(config, sorted(_BOAT_LABELS))
    triggered: list[dict[str, Any]] = []
    for det in previous:
        if str(det.get("label", "")).lower() not in labels:
            continue
        cx, cy = _bbox_center(det.get("bbox", []))
        if _point_in_polygon(cx, cy, polygon):
            continue
        triggered.append(
            {
                **det,
                "label": "ship_deviation",
                "algorithm_code": "ship_deviation",
            }
        )
    return triggered


@register_custom_logic(
    "text_recognition",
    label="Text recognition",
    description="Read scene text with core OCR and emit the recognized string.",
    config_schema={
        "type": "object",
        "properties": {
            "check_interval_seconds": {
                "type": "number",
                "minimum": 0.5,
                "default": 2,
            },
        },
    },
)
def text_recognition(
    frame: np.ndarray,
    previous: list[dict[str, Any]],
    state: dict[str, Any],
    config: dict[str, Any],
) -> list[dict[str, Any]]:
    from ivap_vision.ai_core_ocr import recognize_frame

    interval = float(config.get("check_interval_seconds", 2))
    now = time.monotonic()
    last = float(state.get("ocr_last_at") or 0)
    if last and (now - last) < interval:
        return []
    state["ocr_last_at"] = now
    text = recognize_frame(frame)
    if not text:
        return []
    height, width = frame.shape[:2]
    return [
        {
            "bbox": [0, 0, int(width), int(height)],
            "confidence": 1.0,
            "label": "text_recognition",
            "algorithm_code": "text_recognition",
            "text": text,
            "event_type": "text_recognized",
        }
    ]
