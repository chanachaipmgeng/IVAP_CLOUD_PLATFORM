from fastapi import APIRouter, File, UploadFile, HTTPException, Form
from typing import Optional
import numpy as np
import cv2

from .. import smoke_service

router = APIRouter()


@router.post("/detect/smoke")
async def detect_smoke_fire_endpoint(
    file: UploadFile = File(...),
    camera_id: Optional[str] = Form(None),
    confidence_threshold: Optional[float] = Form(None),
):
    """Smoke / fire detection via YOLO smoke_detection.pt."""
    try:
        contents = await file.read()
        nparr = np.frombuffer(contents, np.uint8)
        image_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if image_bgr is None or image_bgr.size == 0:
            raise HTTPException(status_code=400, detail="Invalid or empty image")
        conf = float(confidence_threshold) if confidence_threshold is not None else None
        result = smoke_service.detect_smoke_fire(
            image_bgr,
            camera_id=camera_id or "",
            confidence_threshold=conf,
        )
        result["message"] = (
            "Smoke/fire detection (YOLO)" if result.get("model_available") else "Smoke/fire (no model file)"
        )
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
