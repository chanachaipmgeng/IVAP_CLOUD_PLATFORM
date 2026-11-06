import io
import logging

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

_face_app = None
_face_app_unavailable: bool = False


def _get_face_app():
    global _face_app, _face_app_unavailable
    if _face_app_unavailable:
        return None
    if _face_app is not None:
        return _face_app

    try:
        from insightface.app import FaceAnalysis

        _face_app = FaceAnalysis(
            name="buffalo_l",
            providers=["CPUExecutionProvider"],
            allowed_modules=["detection", "recognition"],
        )
        _face_app.prepare(ctx_id=-1, det_size=(640, 640))
        logger.info("InsightFace model loaded for embedding extraction")
    except ImportError:
        _face_app_unavailable = True
        logger.info(
            "InsightFace not on API — enrollments are queued to Redis for the inference worker."
        )
        return None
    except Exception:
        _face_app_unavailable = True
        logger.exception("InsightFace failed to initialize on API")
        return None
    return _face_app


def insightface_runtime_available() -> bool:
    """True only when this process can run FaceAnalysis (optional local/dev install)."""
    return _get_face_app() is not None


MIN_FACE_SIZE = 80
MIN_DET_SCORE = 0.5


def extract_embedding(image_bytes: bytes) -> list[float] | None:
    app = _get_face_app()
    if app is None:
        return None

    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    frame = np.array(image)

    faces = app.get(frame)
    if not faces:
        return None

    if len(faces) > 1:
        logger.warning(
            "Multiple faces detected (%d), using highest confidence", len(faces)
        )

    best_face = max(faces, key=lambda f: f.det_score)

    if best_face.det_score < MIN_DET_SCORE:
        logger.warning("Face detection score too low: %.3f", best_face.det_score)
        return None

    bbox = best_face.bbox
    face_w = bbox[2] - bbox[0]
    face_h = bbox[3] - bbox[1]
    if face_w < MIN_FACE_SIZE or face_h < MIN_FACE_SIZE:
        logger.warning(
            "Face too small: %dx%d (min %d)", int(face_w), int(face_h), MIN_FACE_SIZE
        )
        return None

    if best_face.embedding is None:
        return None

    return best_face.embedding.tolist()


def validate_face_image(image_bytes: bytes) -> dict:
    """Check image quality for face enrollment without extracting embedding."""
    app = _get_face_app()
    if app is None:
        return {
            "valid": False,
            "error": "InsightFace not available on API; enrollment is processed by the worker queue.",
        }

    try:
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        frame = np.array(image)
        faces = app.get(frame)
    except Exception as e:
        return {"valid": False, "error": str(e)}

    if not faces:
        return {"valid": False, "error": "No face detected", "face_count": 0}

    best = max(faces, key=lambda f: f.det_score)
    bbox = best.bbox
    face_w, face_h = bbox[2] - bbox[0], bbox[3] - bbox[1]

    issues = []
    if best.det_score < MIN_DET_SCORE:
        issues.append(f"Low confidence ({best.det_score:.2f})")
    if face_w < MIN_FACE_SIZE or face_h < MIN_FACE_SIZE:
        issues.append(f"Face too small ({int(face_w)}x{int(face_h)}px)")
    if len(faces) > 1:
        issues.append(f"Multiple faces detected ({len(faces)})")

    return {
        "valid": len(issues) == 0,
        "face_count": len(faces),
        "confidence": round(float(best.det_score), 3),
        "face_size": [int(face_w), int(face_h)],
        "issues": issues,
    }
