"""Detection filtering, ROI, event-trigger helpers for the AI worker."""

from __future__ import annotations

import re
from typing import Any

import numpy as np

_EVENT_TYPE_CODE_DENY = frozenset({"primary", "unknown"})
_EVENT_TYPE_CODE_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{0,126}$")


def derive_non_face_event_type(
    detections: list[dict[str, Any]],
    model_type: str,
) -> str:
    """Use algorithm_code from the strongest non-face detection when safe; else ``{model_type}_detection``."""
    if not detections:
        return f"{model_type}_detection"
    non_face = [
        d for d in detections if not str(d.get("label") or "").startswith("face")
    ]
    pool = non_face if non_face else detections
    best = max(pool, key=lambda d: float(d.get("confidence") or 0))
    code = best.get("algorithm_code")
    if (
        isinstance(code, str)
        and code not in _EVENT_TYPE_CODE_DENY
        and _EVENT_TYPE_CODE_RE.match(code)
    ):
        return code
    return f"{model_type}_detection"


def filter_detections_by_labels(
    detections: list[dict[str, Any]],
    labels: list[str] | None,
) -> list[dict[str, Any]]:
    """Keep only detections whose label is in ``labels`` (case-insensitive)."""
    if not labels:
        return detections
    allowed = {_event_label_key(str(x)) for x in labels if str(x).strip()}
    if not allowed:
        return detections
    return [
        d for d in detections if _event_label_key(str(d.get("label") or "")) in allowed
    ]


def _per_algorithm_event_thresholds(ai_config: dict[str, Any]) -> dict[str, float]:
    """Map ``algorithm_code`` -> ``event_threshold`` from ``ai_config.models[]``."""
    out: dict[str, float] = {}
    for m in ai_config.get("models") or []:
        if not isinstance(m, dict):
            continue
        code = m.get("algorithm_code")
        et = m.get("event_threshold")
        if not isinstance(code, str) or not code.strip() or et is None:
            continue
        try:
            val = float(et)
        except (TypeError, ValueError):
            continue
        if 0 < val <= 1:
            out[code.strip()] = val
    return out


def _bbox_center_normalized(
    bbox: list[Any], frame_w: int, frame_h: int
) -> tuple[float, float] | None:
    if len(bbox) != 4 or frame_w <= 0 or frame_h <= 0:
        return None
    x1, y1, x2, y2 = (float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
    cx = (x1 + x2) * 0.5 / frame_w
    cy = (y1 + y2) * 0.5 / frame_h
    return cx, cy


def pick_best_bbox_for_crop(
    detections: list[dict[str, Any]],
    labels: set[str],
) -> list[float] | None:
    """Pick highest-confidence detection whose ``label`` is in ``labels``."""
    best_bbox: list[float] | None = None
    best_conf = -1.0
    for d in detections:
        lab = str(d.get("label") or "")
        if lab not in labels:
            continue
        bbox = d.get("bbox")
        if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
            continue
        try:
            conf = float(d.get("confidence") or 0)
        except (TypeError, ValueError):
            conf = 0.0
        if conf > best_conf:
            best_conf = conf
            best_bbox = [float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])]
    return best_bbox


def crop_frame_around_bbox(
    frame: np.ndarray,
    bbox: list[float],
    padding_frac: float,
) -> tuple[np.ndarray, tuple[float, float]]:
    """Crop ``frame`` around ``bbox`` with relative padding; return patch and (off_x, off_y) in full frame."""
    if frame is None or frame.size == 0:
        return frame, (0.0, 0.0)
    h, w = int(frame.shape[0]), int(frame.shape[1])
    x1, y1, x2, y2 = (int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3]))
    bw = max(1, x2 - x1)
    bh = max(1, y2 - y1)
    pad_x = int(bw * padding_frac)
    pad_y = int(bh * padding_frac)
    nx1 = max(0, x1 - pad_x)
    ny1 = max(0, y1 - pad_y)
    nx2 = min(w, x2 + pad_x)
    ny2 = min(h, y2 + pad_y)
    if nx2 <= nx1 + 2 or ny2 <= ny1 + 2:
        return frame, (0.0, 0.0)
    crop = frame[ny1:ny2, nx1:nx2]
    if crop.size == 0:
        return frame, (0.0, 0.0)
    return crop, (float(nx1), float(ny1))


def offset_detection_bboxes(
    detections: list[dict[str, Any]],
    off_x: float,
    off_y: float,
) -> None:
    """Translate bbox coordinates from a crop back to full-frame pixels (in place)."""
    if off_x == 0.0 and off_y == 0.0:
        return
    for d in detections:
        bbox = d.get("bbox")
        if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
            continue
        d["bbox"] = [
            float(bbox[0]) + off_x,
            float(bbox[1]) + off_y,
            float(bbox[2]) + off_x,
            float(bbox[3]) + off_y,
        ]


def point_in_polygon(px: float, py: float, vertices: list[tuple[float, float]]) -> bool:
    """Ray casting; vertices normalized 0–1."""
    n = len(vertices)
    if n < 3:
        return False
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = vertices[i]
        xj, yj = vertices[j]
        if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (
            yj - yi + 1e-18
        ) + xi:
            inside = not inside
        j = i
    return inside


def filter_detections_by_roi(
    detections: list[dict[str, Any]],
    frame_shape: tuple[int, ...],
    ai_config: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Keep detections whose bbox center lies inside ``roi_polygon`` or ``roi_rect`` (normalized)."""
    if not detections or not ai_config:
        return detections
    h, w = int(frame_shape[0]), int(frame_shape[1])
    poly_raw = ai_config.get("roi_polygon")
    rect = ai_config.get("roi_rect")
    if poly_raw and isinstance(poly_raw, list) and len(poly_raw) >= 3:
        verts: list[tuple[float, float]] = []
        for p in poly_raw:
            if isinstance(p, dict) and "x" in p and "y" in p:
                verts.append((float(p["x"]), float(p["y"])))
        if len(verts) < 3:
            return detections

        def inside(det: dict[str, Any]) -> bool:
            bbox = det.get("bbox", [])
            c = _bbox_center_normalized(bbox, w, h)
            if c is None:
                return False
            return point_in_polygon(c[0], c[1], verts)

        return [d for d in detections if inside(d)]
    if rect and isinstance(rect, dict):
        try:
            rx, ry, rw, rh = (
                float(rect["x"]),
                float(rect["y"]),
                float(rect["w"]),
                float(rect["h"]),
            )
        except (KeyError, TypeError, ValueError):
            return detections

        def inside_r(det: dict[str, Any]) -> bool:
            bbox = det.get("bbox", [])
            c = _bbox_center_normalized(bbox, w, h)
            if c is None:
                return False
            cx, cy = c
            return rx <= cx <= rx + rw and ry <= cy <= ry + rh

        return [d for d in detections if inside_r(d)]
    return detections


def _event_label_key(raw: str) -> str:
    """Case-insensitive key for YOLO / PPE class names; strip whitespace."""
    return (raw or "").strip().casefold()


def _event_label_filter(
    config: dict[str, Any],
) -> tuple[str, set[str] | None]:
    """
    Returns (mode, set_or_none). ``set_or None`` is None = no object-label filtering (``any``).
    ``include`` / ``exclude`` use a non-empty set of casefolded keys.
    """
    mode = str(config.get("event_label_mode") or "any").lower()
    if mode not in ("include", "exclude"):
        return ("any", None)
    raw = config.get("event_labels")
    if not isinstance(raw, list) or not raw:
        return ("any", None)
    keys: set[str] = set()
    for item in raw:
        if isinstance(item, str) and item.strip():
            keys.add(_event_label_key(item))
    if not keys:
        return ("any", None)
    return (mode, keys)


def _object_label_allows_event(
    raw_label: str,
    mode: str,
    keys: set[str] | None,
) -> bool:
    """For non-``face*`` detections: apply ``event_label_mode`` + ``event_labels`` when set."""
    if mode == "any" or keys is None:
        return True
    k = _event_label_key(str(raw_label))
    if not k and mode == "include":
        return False
    if not k and mode == "exclude":
        return True
    if mode == "include":
        return k in keys
    if mode == "exclude":
        return k not in keys
    return True


def should_trigger_event(
    detections: list[dict[str, Any]],
    ai_config: dict[str, Any] | None,
) -> bool:
    return bool(detections_triggering_event(detections, ai_config))


def detections_triggering_event(
    detections: list[dict[str, Any]],
    ai_config: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Detections that pass confidence + label filters for event emission."""
    if not detections:
        return []

    config = ai_config or {}
    default_threshold = float(config.get("event_threshold", 0.5))
    per_algo = _per_algorithm_event_thresholds(config)
    alert_mode = config.get("face_alert_mode", "all")
    label_mode, label_keys = _event_label_filter(config)

    out: list[dict[str, Any]] = []
    for det in detections:
        conf = det.get("confidence", 0)
        acode = det.get("algorithm_code")
        threshold = default_threshold
        if isinstance(acode, str) and acode in per_algo:
            threshold = per_algo[acode]
        if conf < threshold:
            continue

        label = det.get("label", "")
        if str(label).startswith("face"):
            if alert_mode == "unknown_only" and det.get("matched_user"):
                continue
            if alert_mode == "known_only" and not det.get("matched_user"):
                continue
            out.append(det)
            continue

        if not _object_label_allows_event(str(label), label_mode, label_keys):
            continue
        out.append(det)

    return out
