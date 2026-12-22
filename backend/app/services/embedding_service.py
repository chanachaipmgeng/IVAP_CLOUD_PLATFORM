"""Face enrollment embeddings via the shared InsightFace cache.

The API process and the GPU worker both call ``FaceRecognizer.get_embedding``
so enrollment quality (score and face size) lives in one place. When InsightFace
is not installed on the API, callers queue the image for the worker.
"""

import io
import logging
from collections.abc import Callable
from typing import cast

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
    # Optional shared ai-core face process (AI_CORE_FACE_URL + AI_CORE_API_KEY).
    try:
        from app.services.ai_core_face import ai_core_face_enabled, face_embed

        if ai_core_face_enabled():
            remote = face_embed(image_bytes, max_faces=1)
            if remote is not None:
                faces = remote.get("faces") or []
                if not faces:
                    return None
                emb = faces[0].get("embedding") or []
                if len(emb) != 512:
                    logger.warning(
                        "ai-core face embed dim %s != 512; ignoring", len(emb)
                    )
                else:
                    return [float(v) for v in emb]
            from ivap_vision.ai_core_cutover import ai_core_direct_fallback

            if not ai_core_direct_fallback():
                return None
    except Exception:
        logger.exception("ai-core face embed path crashed")
        try:
            from app.services.ai_core_face import ai_core_face_enabled
            from ivap_vision.ai_core_cutover import ai_core_direct_fallback

            if ai_core_face_enabled() and not ai_core_direct_fallback():
                return None
        except Exception:
            pass

    recognizer = _recognizer()
    if recognizer is None:
        return None

    embedding = recognizer.get_embedding(_bgr_frame(image_bytes))
    if embedding is None:
        return None
    return cast("list[float]", np.asarray(embedding, dtype=np.float32).tolist())


def validate_face_image(image_bytes: bytes) -> dict:
    """Check image quality for face enrollment without storing an embedding."""
    try:
        from app.services.ai_core_face import (
            ai_core_face_enabled,
            face_detect,
            face_quality,
        )

        if ai_core_face_enabled():
            q = face_quality(image_bytes)
            det = face_detect(image_bytes)
            if q is not None and det is not None:
                faces = det.get("faces") or []
                if not faces:
                    return {
                        "valid": False,
                        "error": "No face detected",
                        "face_count": 0,
                    }
                best = max(faces, key=lambda f: float(f.get("score") or 0.0))
                face_w = float(best.get("width") or 0.0)
                face_h = float(best.get("height") or 0.0)
                score = float(best.get("score") or 0.0)
                issues = list((q.get("scores") or {}).get("issues") or [])
                if not q.get("ok"):
                    reason = q.get("reason") or "Quality check failed"
                    if reason not in issues:
                        issues.append(reason)
                if score < MIN_DET_SCORE:
                    issues.append(f"Low confidence ({score:.2f})")
                if face_w < MIN_FACE_SIZE or face_h < MIN_FACE_SIZE:
                    issues.append(f"Face too small ({int(face_w)}x{int(face_h)}px)")
                if len(faces) > 1:
                    issues.append(f"Multiple faces detected ({len(faces)})")
                return {
                    "valid": len(issues) == 0 and bool(q.get("ok")),
                    "face_count": len(faces),
                    "confidence": round(score, 3),
                    "face_size": [int(face_w), int(face_h)],
                    "issues": issues,
                    "provider": "ai-core",
                }
            from ivap_vision.ai_core_cutover import ai_core_direct_fallback

            if not ai_core_direct_fallback():
                return {
                    "valid": False,
                    "error": "AI core face quality/detect failed",
                    "face_count": 0,
                }
    except Exception:
        logger.exception("ai-core face validate path crashed")
        try:
            from app.services.ai_core_face import ai_core_face_enabled
            from ivap_vision.ai_core_cutover import ai_core_direct_fallback

            if ai_core_face_enabled() and not ai_core_direct_fallback():
                return {
                    "valid": False,
                    "error": "AI core face quality/detect failed",
                    "face_count": 0,
                }
        except Exception:
            pass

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
