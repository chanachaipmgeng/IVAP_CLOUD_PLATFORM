import base64
import io
import time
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


def should_trigger_event(
    detections: list[dict[str, Any]],
    ai_config: dict[str, Any] | None,
) -> bool:
    if not detections:
        return False

    config = ai_config or {}
    threshold = config.get("event_threshold", 0.5)
    alert_mode = config.get("face_alert_mode", "all")

    for det in detections:
        conf = det.get("confidence", 0)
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
    """Write a list of frames as an MP4 video file. Returns True on success."""
    if not frames:
        return False
    try:
        h, w = frames[0].shape[:2]
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(path, fourcc, float(fps), (w, h))
        for f in frames:
            writer.write(f)
        writer.release()
        return True
    except Exception:
        return False
