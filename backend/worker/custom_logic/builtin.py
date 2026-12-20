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
