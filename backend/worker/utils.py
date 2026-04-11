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
        cv2.rectangle(annotated, (x1, y1), (x2, y2), box_color, thickness)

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
            cv2.rectangle(annotated, (x1, y1 - th - 8), (x1 + tw + 4, y1), box_color, -1)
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

    threshold = 0.5
    if ai_config:
        threshold = ai_config.get("event_threshold", threshold)

    for det in detections:
        conf = det.get("confidence", 0)
        if conf >= threshold:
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
