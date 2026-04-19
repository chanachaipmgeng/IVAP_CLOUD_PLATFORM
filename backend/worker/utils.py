import base64
import io
import os
import re
import time
from datetime import datetime
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def frame_to_bytes(frame: np.ndarray, quality: int = 80) -> bytes:
    _, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return buffer.tobytes()


def frame_to_base64(frame: np.ndarray) -> str:
    return base64.b64encode(frame_to_bytes(frame)).decode("utf-8")


def _pick_box_color(det: dict[str, Any], default: tuple[int, int, int]) -> tuple[int, int, int]:
    """Green for known faces, red for unknown, default for other detections."""
    label = det.get("label", "")
    if not label.startswith("face"):
        return default
    if det.get("matched_user"):
        return (0, 220, 0)   # green – known
    return (0, 0, 220)       # red – unknown


def draw_bounding_boxes(
    frame: np.ndarray,
    detections: list[dict[str, Any]],
    box_color: tuple[int, int, int] = (0, 255, 0),
    thickness: int = 2,
) -> np.ndarray:
    annotated = frame.copy()
    for det in detections:
        bbox = det.get("bbox", [])
        if len(bbox) != 4:
            continue

        x1, y1, x2, y2 = [int(c) for c in bbox]
        color = _pick_box_color(det, box_color)
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, thickness)

        label = det.get("label", "")
        confidence = det.get("confidence")
        if confidence is not None:
            label = f"{label} {confidence:.0%}" if label else f"{confidence:.0%}"

        if label:
            font_scale = 0.6
            font_thickness = 1
            (tw, th), _ = cv2.getTextSize(
                label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, font_thickness
            )
            cv2.rectangle(annotated, (x1, y1 - th - 8), (x1 + tw + 4, y1), color, -1)
            cv2.putText(
                annotated, label, (x1 + 2, y1 - 4),
                cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), font_thickness,
            )

    return annotated


_EVENT_TYPE_CODE_DENY = frozenset({"primary", "unknown"})
_EVENT_TYPE_CODE_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{0,126}$")


def derive_non_face_event_type(
    detections: list[dict[str, Any]],
    model_type: str,
) -> str:
    """Use algorithm_code from the strongest non-face detection when safe; else ``{model_type}_detection``."""
    if not detections:
        return f"{model_type}_detection"
    non_face = [d for d in detections if not str(d.get("label") or "").startswith("face")]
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


def _bbox_center_normalized(bbox: list[Any], frame_w: int, frame_h: int) -> tuple[float, float] | None:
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
        if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi + 1e-18) + xi:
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


def should_trigger_event(
    detections: list[dict[str, Any]],
    ai_config: dict[str, Any] | None,
) -> bool:
    if not detections:
        return False

    config = ai_config or {}
    default_threshold = float(config.get("event_threshold", 0.5))
    per_algo = _per_algorithm_event_thresholds(config)
    alert_mode = config.get("face_alert_mode", "all")

    for det in detections:
        conf = det.get("confidence", 0)
        acode = det.get("algorithm_code")
        threshold = default_threshold
        if isinstance(acode, str) and acode in per_algo:
            threshold = per_algo[acode]
        if conf < threshold:
            continue

        label = det.get("label", "")
        if label.startswith("face"):
            if alert_mode == "unknown_only" and det.get("matched_user"):
                continue
            if alert_mode == "known_only" and not det.get("matched_user"):
                continue
            return True

        return True

    return False


class FPSLimiter:
    def __init__(self, target_fps: int = 30):
        self._interval = 1.0 / target_fps
        self._last_time = 0.0

    def should_process(self) -> bool:
        now = time.monotonic()
        if now - self._last_time >= self._interval:
            self._last_time = now
            return True
        return False


class FrameRingBuffer:
    """Fixed-size ring buffer that stores the last *N* frames for clip recording.

    Pre-event frames are always kept so that when a detection triggers,
    the clip includes context before and after the moment of detection.
    """

    def __init__(self, max_seconds: float = 5.0, fps: int = 10):
        self._max_len = max(int(max_seconds * fps), 1)
        self._fps = fps
        self._frames: list[np.ndarray] = []

    @property
    def fps(self) -> int:
        return self._fps

    def push(self, frame: np.ndarray) -> None:
        self._frames.append(frame)
        if len(self._frames) > self._max_len:
            self._frames.pop(0)

    def get_frames(self) -> list[np.ndarray]:
        return list(self._frames)

    def clear(self) -> None:
        self._frames.clear()


def write_clip(frames: list[np.ndarray], path: str, fps: int = 10) -> bool:
    """Write frames as MP4. Uses a ``.part`` file then ``os.replace`` so other processes never read a half-written file."""
    if not frames:
        return False
    part_path = f"{path}.part"
    try:
        if os.path.isfile(part_path):
            os.unlink(part_path)
    except OSError:
        pass

    writer: cv2.VideoWriter | None = None
    ok = False
    try:
        h, w = frames[0].shape[:2]
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(part_path, fourcc, float(fps), (w, h))
        if writer.isOpened():
            for f in frames:
                writer.write(f)
            ok = True
    except Exception:
        ok = False
    finally:
        if writer is not None:
            writer.release()

    if not ok:
        try:
            if os.path.isfile(part_path):
                os.unlink(part_path)
        except OSError:
            pass
        return False

    try:
        os.replace(part_path, path)
    except OSError:
        try:
            if os.path.isfile(part_path):
                os.unlink(part_path)
        except OSError:
            pass
        return False
    return True


def is_within_schedule(schedule_config: dict | None) -> bool:
    """
    Check if the current server time is within the allowed AI schedule.
    Schedule object: { enabled: bool, days: list[str], time_start: str, time_end: str }
    """
    if not schedule_config or not schedule_config.get("enabled"):
        return True

    days = schedule_config.get("days", [])
    if not days:
        return True

    now = datetime.now()
    current_day = now.strftime("%a")  # "Mon", "Tue", ...
    if current_day not in days:
        return False

    t_start = schedule_config.get("time_start", "00:00")
    t_end = schedule_config.get("time_end", "23:59")

    current_time_str = now.strftime("%H:%M")
    return t_start <= current_time_str <= t_end
