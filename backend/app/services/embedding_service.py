"""Face enrollment embeddings via the shared InsightFace cache.

The API process and the GPU worker both call ``FaceRecognizer.get_embedding``
so enrollment quality (score and face size) lives in one place. When InsightFace
is not installed on the API, callers queue the image for the worker.
"""

import io
import logging
from collections.abc import Callable

import numpy as np
from PIL import Image

from ivap_vision.models.face_recognizer import MIN_DET_SCORE, MIN_FACE_SIZE

logger = logging.getLogger(__name__)

_release: Callable[[], None] | None = None
_unavailable: bool = False


def _bgr_frame(image_bytes: bytes) -> np.ndarray:
    """InsightFace expects BGR, matching ``cv2.imread`` on the worker."""
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    rgb = np.asarray(image)
    return np.ascontiguousarray(rgb[:, :, ::-1])


def _recognizer():
    """Return a cached CPU FaceRecognizer, or None when InsightFace cannot load."""
    global _release, _unavailable
    if _unavailable:
        return None
    try:
        from ivap_vision.model_cache import acquire_face

        recognizer, release = acquire_face("cpu", None, (640, 640))
    except ImportError:
        _unavailable = True
        logger.info(
            "InsightFace not on API — enrollments are queued to Redis for the inference worker."
        )
        return None
    except Exception:
        _unavailable = True
        logger.exception("InsightFace failed to initialize on API")
        return None
    if _release is None:
        _release = release
    else:
        release()
    return recognizer


def insightface_runtime_available() -> bool:
    """True only when this process can run FaceAnalysis (optional local/dev install)."""
    return _recognizer() is not None


def extract_embedding(image_bytes: bytes) -> list[float] | None:
    recognizer = _recognizer()
    if recognizer is None:
        return None

    embedding = recognizer.get_embedding(_bgr_frame(image_bytes))
    if embedding is None:
        return None
    return np.asarray(embedding, dtype=np.float32).tolist()


def validate_face_image(image_bytes: bytes) -> dict:
    """Check image quality for face enrollment without storing an embedding."""
    recognizer = _recognizer()
    if recognizer is None:
        return {
            "valid": False,
            "error": "InsightFace not available on API; enrollment is processed by the worker queue.",
        }

    try:
        detections = recognizer.predict(_bgr_frame(image_bytes))
    except Exception as e:
        return {"valid": False, "error": str(e)}

    if not detections:
        return {"valid": False, "error": "No face detected", "face_count": 0}

    best = max(detections, key=lambda det: float(det.get("confidence") or 0.0))
    bbox = best.get("bbox") or [0, 0, 0, 0]
    face_w = float(bbox[2]) - float(bbox[0])
    face_h = float(bbox[3]) - float(bbox[1])
    score = float(best.get("confidence") or 0.0)

    issues = []
    if score < MIN_DET_SCORE:
        issues.append(f"Low confidence ({score:.2f})")
    if face_w < MIN_FACE_SIZE or face_h < MIN_FACE_SIZE:
        issues.append(f"Face too small ({int(face_w)}x{int(face_h)}px)")
    if len(detections) > 1:
        issues.append(f"Multiple faces detected ({len(detections)})")

    return {
        "valid": len(issues) == 0,
        "face_count": len(detections),
        "confidence": round(score, 3),
        "face_size": [int(face_w), int(face_h)],
        "issues": issues,
    }
