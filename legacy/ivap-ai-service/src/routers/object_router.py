from fastapi import APIRouter, File, UploadFile, HTTPException
import io
from PIL import Image

router = APIRouter()


@router.post("/detect/objects")
async def detect_objects(file: UploadFile = File(...)):
    """Object detection (mock). Returns placeholder detections."""
    try:
        contents = await file.read()
        Image.open(io.BytesIO(contents))
        return {
            "filename": file.filename,
            "detections": [
                {"class": "person", "confidence": 0.95, "bbox": [100, 100, 200, 300]},
                {"class": "car", "confidence": 0.88, "bbox": [300, 200, 500, 400]},
            ],
            "message": "Detection successful (Mock Data)",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
