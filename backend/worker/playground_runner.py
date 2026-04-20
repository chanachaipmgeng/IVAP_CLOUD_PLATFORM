"""
Synchronous playground inference — runs inside the GPU worker only.
"""

from __future__ import annotations

import logging
import os
import time
import uuid as uuid_mod

import numpy as np

from worker.config import get_worker_settings
from worker.model_cache import acquire_face, acquire_yolo
from worker.model_path_utils import insightface_bundle_name, resolve_model_path

logger = logging.getLogger(__name__)

PLAYGROUND_DIR = os.environ.get("PLAYGROUND_DIR", "/app/playground")


def _yolo_device() -> str:
    s = get_worker_settings()
    return (s.WORKER_DEVICE or "cpu").strip() or "cpu"


def run_playground_inference_sync(
    image_bytes: bytes,
    algorithm_code: str,
    confidence: float,
    model_path: str | None,
) -> dict:
    """
    Returns a dict compatible with PlaygroundResult (detections, annotated_image_url,
    processing_time_ms, demo_mode, demo_message). On failure raises Exception.
    """
    import cv2

    start = time.monotonic()
    nparr = np.frombuffer(image_bytes, np.uint8)
    frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError("Invalid image file")

    from worker.utils import draw_bounding_boxes

    if algorithm_code in ("insightface", "face_recognition", "face"):
        bundle = insightface_bundle_name(model_path)
        recognizer, rel_fr = acquire_face("cpu", bundle, (640, 640))
        try:
            detections = recognizer.predict(frame)
        finally:
            rel_fr()
    else:
        settings = get_worker_settings()
        resolved = resolve_model_path(model_path)
        detector, rel_y = acquire_yolo(_yolo_device(), resolved)
        try:
            detections = detector.predict(
                frame,
                conf=confidence,
                iou=settings.DEFAULT_NMS_THRESHOLD,
            )
        finally:
            rel_y()

    annotated = draw_bounding_boxes(frame, detections)
    os.makedirs(PLAYGROUND_DIR, exist_ok=True)
    fname = f"pg_{uuid_mod.uuid4().hex[:8]}.jpg"
    fpath = os.path.join(PLAYGROUND_DIR, fname)
    cv2.imwrite(fpath, annotated)
    annotated_url = f"/playground/{fname}"

    elapsed = (time.monotonic() - start) * 1000
    return {
        "detections": detections,
        "annotated_image_url": annotated_url,
        "processing_time_ms": round(elapsed, 1),
        "demo_mode": False,
        "demo_message": None,
    }
