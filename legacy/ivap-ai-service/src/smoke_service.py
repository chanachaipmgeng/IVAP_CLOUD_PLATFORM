"""
Smoke / fire detection ด้วย YOLO — ใช้ไฟล์เดียวกับ main API (models/smoke_detection.pt)
คืน hazards[] ให้ main API ใช้ตรงเมื่อ REMOTE_SMOKE_INFERENCE=true
"""
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np

from . import config as cfg

logger = logging.getLogger(__name__)

SMOKE_MODEL_PATH = cfg.SMOKE_MODEL_PATH
SMOKE_CONFIDENCE_THRESHOLD = float(os.environ.get("SMOKE_CONFIDENCE_THRESHOLD", "0.7"))

_smoke_model = None


def _canonical_smoke_fire_class(raw: str) -> Optional[str]:
    if not raw:
        return None
    n = str(raw).strip().lower().replace(" ", "_").replace("-", "_")
    aliases = {
        "flame": "fire",
        "flames": "fire",
        "burning": "fire",
        "cigarette_smoke": "smoke",
        "cigar_smoke": "smoke",
    }
    n = aliases.get(n, n)
    if n in ("smoke", "fire"):
        return n
    return None


def _get_smoke_model():
    global _smoke_model
    if _smoke_model is not None:
        return _smoke_model
    path = Path(SMOKE_MODEL_PATH)
    if not path.exists():
        logger.warning("Smoke model not found at %s", SMOKE_MODEL_PATH)
        return None
    try:
        from ultralytics import YOLO

        _smoke_model = YOLO(str(path))
        logger.info("Smoke/fire model loaded from %s", SMOKE_MODEL_PATH)
        return _smoke_model
    except Exception as e:
        logger.warning("Smoke model load failed: %s", e)
        return None


def _run_smoke_detection(image_bgr: np.ndarray, confidence_threshold: float) -> List[Dict[str, Any]]:
    model = _get_smoke_model()
    if model is None:
        return []
    try:
        results = model.predict(image_bgr, verbose=False, conf=confidence_threshold)
        detections: List[Dict[str, Any]] = []
        for r in results:
            if r.boxes is None:
                continue
            names = r.names or {}
            for i in range(len(r.boxes)):
                box = r.boxes.xyxy[i].cpu().numpy()
                conf = float(r.boxes.conf[i].cpu().numpy())
                cls = int(r.boxes.cls[i].cpu().numpy())
                class_name = names.get(cls, f"class_{cls}")
                detections.append(
                    {
                        "class_name": class_name,
                        "confidence": conf,
                        "bbox": box.tolist(),
                        "class_id": cls,
                        "timestamp": datetime.now().isoformat(),
                    }
                )
        return detections
    except Exception as e:
        logger.warning("Smoke inference failed: %s", e)
        return []


def detect_smoke_fire(
    image_bgr: np.ndarray,
    camera_id: str = "",
    confidence_threshold: Optional[float] = None,
) -> Dict[str, Any]:
    conf = confidence_threshold if confidence_threshold is not None else SMOKE_CONFIDENCE_THRESHOLD
    ts = datetime.now().isoformat()
    cam = camera_id or ""

    model_ok = _get_smoke_model() is not None
    out: Dict[str, Any] = {
        "camera_id": cam,
        "hazards": [],
        "detections": [],
        "timestamp": ts,
        "model_available": model_ok,
        "model_status": "ready" if model_ok else "unavailable",
    }

    dets = _run_smoke_detection(image_bgr, conf)
    out["detections"] = dets

    hazards: List[Dict[str, Any]] = []
    for detection in dets:
        cn = _canonical_smoke_fire_class(str(detection.get("class_name", "")))
        if cn not in ("smoke", "fire"):
            continue
        det = dict(detection)
        det["class_name"] = cn
        hazards.append(
            {
                "type": "smoke_detection" if cn == "smoke" else "fire_detection",
                "severity": "critical",
                "message": f"{cn.title()} detected",
                "camera_id": cam,
                "detection": det,
                "timestamp": ts,
            }
        )
    out["hazards"] = hazards
    return out
