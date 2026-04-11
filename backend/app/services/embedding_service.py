import io
import logging
from typing import Optional

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

_face_app = None


def _get_face_app():
    global _face_app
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
        logger.warning(
            "insightface not installed. Face embeddings will be extracted "
            "via worker queue instead. Install insightface for direct extraction."
        )
        return None
    return _face_app


def extract_embedding(image_bytes: bytes) -> Optional[list[float]]:
    app = _get_face_app()
    if app is None:
        return None

    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    frame = np.array(image)

    faces = app.get(frame)
    if not faces:
        return None

    best_face = max(faces, key=lambda f: f.det_score)
    if best_face.embedding is None:
        return None

    return best_face.embedding.tolist()
