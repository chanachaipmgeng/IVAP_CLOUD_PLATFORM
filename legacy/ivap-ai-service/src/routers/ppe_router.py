from fastapi import APIRouter, File, UploadFile, HTTPException, Form
from typing import Optional
import numpy as np
import cv2

from .. import ppe_service

router = APIRouter()


@router.post("/detect/ppe")
async def detect_ppe(
    file: UploadFile = File(...),
    camera_id: Optional[str] = Form(None),
    confidence_threshold: Optional[float] = Form(None),
):
    """PPE detection (helmet, safety vest) via YOLO ppe_detection.pt."""
    try:
        contents = await file.read()
        nparr = np.frombuffer(contents, np.uint8)
        image_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if image_bgr is None or image_bgr.size == 0:
            raise HTTPException(status_code=400, detail="Invalid or empty image")
        conf = float(confidence_threshold) if confidence_threshold is not None else None
        result = ppe_service.detect_ppe(
            image_bgr,
            camera_id=camera_id or "",
            confidence_threshold=conf,
        )
        result["message"] = (
            "PPE detection (YOLO)" if result.get("model_type") == "trained" else "PPE detection (no model — mock)"
        )
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
