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

from worker.face_matcher import match_face

from worker.model_cache import acquire_face, acquire_yolo

from worker.model_path_utils import insightface_bundle_name, resolve_model_path



logger = logging.getLogger(__name__)



PLAYGROUND_DIR = os.environ.get("PLAYGROUND_DIR", "/app/playground")





def _infer_device() -> str:
    """Device for playground YOLO + InsightFace (same as pipeline / warmup cache)."""
    s = get_worker_settings()
    return (s.WORKER_DEVICE or "cpu").strip() or "cpu"





def _strip_sensitive_detection_fields(detections: list[dict]) -> list[dict]:

    cleaned: list[dict] = []

    for det in detections:

        row = dict(det)

        row.pop("embedding", None)

        cleaned.append(row)

    return cleaned





def _apply_face_matching(

    detections: list[dict],

    *,

    company_id: str | None,

    face_threshold: float,

) -> None:

    if not company_id:

        return

    settings = get_worker_settings()

    db_url = settings.DATABASE_URL

    for det in detections:
        if "embedding" not in det:
            continue
        try:

            result = match_face(

                det["embedding"],

                company_id,

                db_url,

                threshold=face_threshold,

            )

            if result:

                det["matched_user"] = result["full_name"]

                det["matched_user_id"] = result["user_id"]

                det["similarity"] = result["similarity"]

                det["label"] = f"face:{result['full_name']}"

            else:

                det["matched_user"] = None

                det["label"] = "face:Unknown"

        except Exception:

            logger.exception("Playground face matching failed")





def run_playground_inference_sync(

    image_bytes: bytes,

    algorithm_code: str,

    confidence: float,

    model_path: str | None,

    *,

    company_id: str | None = None,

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



    height, width = frame.shape[:2]

    from worker.utils import draw_bounding_boxes



    resolved_path: str | None = None

    algo = (algorithm_code or "yolov8").lower()



    if algo in ("insightface", "face_recognition", "face"):

        bundle = insightface_bundle_name(model_path)

        resolved_path = bundle

        recognizer, rel_fr = acquire_face(_infer_device(), bundle, (640, 640))

        try:

            detections = recognizer.predict(frame)

        finally:

            rel_fr()

        _apply_face_matching(

            detections,

            company_id=company_id,

            face_threshold=float(confidence),

        )

    else:

        settings = get_worker_settings()

        resolved = resolve_model_path(model_path)

        resolved_path = resolved

        detector, rel_y = acquire_yolo(_infer_device(), resolved)

        try:

            detections = detector.predict(

                frame,

                conf=confidence,

                iou=settings.DEFAULT_NMS_THRESHOLD,

            )

        finally:

            rel_y()



    safe_detections = _strip_sensitive_detection_fields(detections)

    annotated = draw_bounding_boxes(frame, detections)

    os.makedirs(PLAYGROUND_DIR, exist_ok=True)

    fname = f"pg_{uuid_mod.uuid4().hex[:8]}.jpg"

    fpath = os.path.join(PLAYGROUND_DIR, fname)

    cv2.imwrite(fpath, annotated)

    annotated_url = f"/playground/{fname}"



    elapsed = (time.monotonic() - start) * 1000

    return {

        "detections": safe_detections,

        "annotated_image_url": annotated_url,

        "processing_time_ms": round(elapsed, 1),

        "demo_mode": False,

        "demo_message": None,

        "input_meta": {"width": width, "height": height},

        "model_used": {

            "resolved_path": resolved_path,

            "is_default": not bool((model_path or "").strip()),

            "algorithm_code": algorithm_code,

        },

    }


