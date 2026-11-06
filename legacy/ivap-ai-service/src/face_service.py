"""
Face embedding ด้วย InsightFace — ให้ผลเหมือน main API เดิม (largest face, normalize 512-d)
"""
import logging
import os
from typing import List, Optional

import numpy as np

logger = logging.getLogger(__name__)

# Lazy-loaded InsightFace app
_face_app = None

# โฟลเดอร์เก็บ model (InsightFace จะโหลด buffalo_l ครั้งแรกที่รัน)
INSIGHTFACE_ROOT = os.environ.get("INSIGHTFACE_ROOT", "/app/models")


def _get_face_app():
    """โหลด InsightFace (buffalo_l) ครั้งแรกที่เรียก"""
    global _face_app
    if _face_app is not None:
        return _face_app
    try:
        from insightface.app import FaceAnalysis
        os.makedirs(INSIGHTFACE_ROOT, exist_ok=True)
        # ใช้ buffalo_l เหมือนที่นิยมใช้ — มี det + rec (ตรงกับ main API ที่ใช้ InsightFace)
        _face_app = FaceAnalysis(
            name="buffalo_l",
            root=INSIGHTFACE_ROOT,
            allowed_modules=["detection", "recognition"],
        )
        # ctx_id: 0 = GPU 0, -1 = CPU (เหมือน main API เมื่อไม่ใช้ cuda)
        _face_app.prepare(ctx_id=-1, det_size=(640, 640))
        logger.info("InsightFace (buffalo_l) loaded for face embedding")
        return _face_app
    except Exception as e:
        logger.warning("InsightFace not available: %s — face/embedding will return None", e)
        return None


def get_face_embedding(image_bgr: np.ndarray) -> Optional[List[float]]:
    """
    สกัด face embedding จากรูป BGR (OpenCV) — ใช้ใบหน้าที่ใหญ่ที่สุด, normalize แล้วคืน 512-d
    คืน None ถ้าไม่เจอหน้า หรือ InsightFace โหลดไม่ได้
    """
    app = _get_face_app()
    if app is None:
        return None
    if image_bgr is None or image_bgr.size == 0:
        return None
    try:
        faces = app.get(image_bgr)
        if not faces:
            return None
        # เรียงตามพื้นที่ (ใบหน้าใหญ่สุดก่อน) เหมือน main API
        faces = sorted(
            faces,
            key=lambda x: (x.bbox[2] - x.bbox[0]) * (x.bbox[3] - x.bbox[1]),
            reverse=True,
        )
        embedding = faces[0].embedding
        # Normalize
        norm = np.linalg.norm(embedding)
        if norm > 0:
            embedding = embedding / norm
        return embedding.tolist()
    except Exception as e:
        logger.warning("InsightFace get_face_embedding failed: %s", e)
        return None
