from fastapi import APIRouter, File, UploadFile, HTTPException
import numpy as np
import cv2

from .. import face_service

router = APIRouter()


@router.post("/detect/faces")
async def detect_faces(file: UploadFile = File(...)):
    """Face detection via InsightFace."""
    try:
        contents = await file.read()
        nparr = np.frombuffer(contents, np.uint8)
        image_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if image_bgr is None or image_bgr.size == 0:
            raise HTTPException(status_code=400, detail="Invalid or empty image")
        app = face_service._get_face_app()
        if app is None:
            return {
                "filename": file.filename,
                "face_count": 0,
                "locations": [],
                "message": "InsightFace not available",
            }
        faces = app.get(image_bgr)
        locations = [list(f.bbox.astype(int)) for f in faces]
        return {
            "filename": file.filename,
            "face_count": len(faces),
            "locations": locations,
            "message": "Face detection (InsightFace)",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/face/embedding")
async def get_face_embedding(file: UploadFile = File(...)):
    """Extract face embedding (512-d) via InsightFace (buffalo_l)."""
    try:
        contents = await file.read()
        nparr = np.frombuffer(contents, np.uint8)
        image_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if image_bgr is None or image_bgr.size == 0:
            raise HTTPException(status_code=400, detail="Invalid or empty image")
        embedding = face_service.get_face_embedding(image_bgr)
        if embedding is None:
            return {
                "filename": file.filename,
                "embedding": None,
                "message": "No face detected",
            }
        return {
            "filename": file.filename,
            "embedding": embedding,
            "message": "Face embedding extracted (InsightFace)",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
