"""
PPE detection ด้วย YOLO model เดียวกับ main API (ppe_detection.pt)
Classes: person, helmet, no_helmet, safety_vest, no_safety_vest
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

PPE_MODEL_PATH = cfg.PPE_MODEL_PATH
PPE_CONFIDENCE_THRESHOLD = float(os.environ.get("PPE_CONFIDENCE_THRESHOLD", "0.5"))

_ppe_model = None


def _get_ppe_model():
    """โหลด YOLO PPE model ครั้งแรกที่เรียก"""
    global _ppe_model
    if _ppe_model is not None:
        return _ppe_model
    path = Path(PPE_MODEL_PATH)
    if not path.exists():
        logger.warning("PPE model not found at %s — use mock result", PPE_MODEL_PATH)
        return None
    try:
        from ultralytics import YOLO
        _ppe_model = YOLO(str(path))
        logger.info("PPE model loaded from %s", PPE_MODEL_PATH)
        return _ppe_model
    except Exception as e:
        logger.warning("PPE model load failed: %s — use mock result", e)
        return None


def _preprocess_image(image_bgr: np.ndarray) -> np.ndarray:
    """Preprocessing เบา ๆ ก่อนส่งเข้า PPE (CLAHE เมื่อแสงน้อย, sharpen เมื่อเบลอ)"""
    try:
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        mean_brightness = float(np.mean(gray))
        laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
        out = image_bgr
        if mean_brightness < 50:
            lab = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2LAB)
            l, a, b = cv2.split(lab)
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            cl = clahe.apply(l)
            out = cv2.cvtColor(cv2.merge((cl, a, b)), cv2.COLOR_LAB2BGR)
        if laplacian_var < 100:
            kernel = np.array([[-1, -1, -1], [-1, 9, -1], [-1, -1, -1]])
            out = cv2.filter2D(out, -1, kernel)
        return out
    except Exception:
        return image_bgr


def _run_ppe_detection(image_bgr: np.ndarray, confidence_threshold: float) -> List[Dict[str, Any]]:
    """รัน YOLO inference ได้ list of {class_name, confidence, bbox}"""
    model = _get_ppe_model()
    if model is None:
        return []
    try:
        img = _preprocess_image(image_bgr)
        results = model.predict(img, verbose=False, conf=confidence_threshold)
        detections = []
        for r in results:
            if r.boxes is None:
                continue
            names = r.names or {}
            for i in range(len(r.boxes)):
                box = r.boxes.xyxy[i].cpu().numpy()
                conf = float(r.boxes.conf[i].cpu().numpy())
                cls = int(r.boxes.cls[i].cpu().numpy())
                class_name = names.get(cls, f"class_{cls}")
                detections.append({
                    "class_name": class_name,
                    "confidence": conf,
                    "bbox": box.tolist(),
                })
        return detections
    except Exception as e:
        logger.warning("PPE inference failed: %s", e)
        return []


def detect_ppe(
    image_bgr: np.ndarray,
    camera_id: str = "",
    confidence_threshold: Optional[float] = None,
) -> Dict[str, Any]:
    """
    ตรวจจับ PPE — โครงผลลัพธ์เดียวกับ main API
    ใช้ model ppe_detection.pt (YOLO) เดียวกับ API
    """
    conf = confidence_threshold if confidence_threshold is not None else PPE_CONFIDENCE_THRESHOLD
    ts = datetime.now().isoformat()

    results = {
        "helmet_detected": False,
        "safety_vest_detected": False,
        "violations": [],
        "detections": [],
        "helmet_locations": [],
        "safety_vest_locations": [],
        "compliance_status": "non_compliant",
        "timestamp": ts,
        "model_type": "mock",
        "model_status": "unavailable",
        "camera_id": camera_id or "",
        "message": "PPE detection",
    }

    ppe_detections = _run_ppe_detection(image_bgr, conf)
    results["detections"] = ppe_detections

    if not ppe_detections:
        return results

    results["model_type"] = "trained"
    results["model_status"] = "ready"
    person_detections = []
    helmet_locations = []
    safety_vest_locations = []

    for detection in ppe_detections:
        class_name = detection.get("class_name", "").lower()
        bbox = detection.get("bbox", [])
        confidence = detection.get("confidence", 0.0)
        location_data = None
        if len(bbox) >= 4:
            x1, y1, x2, y2 = float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])
            location_data = {
                "bbox": [x1, y1, x2, y2],
                "x": int(x1),
                "y": int(y1),
                "width": int(x2 - x1),
                "height": int(y2 - y1),
                "confidence": confidence,
                "class_name": class_name,
            }
        if class_name == "helmet":
            results["helmet_detected"] = True
            if location_data:
                helmet_locations.append(location_data)
        elif class_name == "safety_vest":
            results["safety_vest_detected"] = True
            if location_data:
                safety_vest_locations.append(location_data)
        elif class_name == "no_helmet":
            results["violations"].append({
                "type": "helmet_violation",
                "severity": "high",
                "message": "Person detected without helmet",
                "camera_id": camera_id,
                "detection": detection,
                "timestamp": ts,
            })
        elif class_name == "no_safety_vest":
            results["violations"].append({
                "type": "safety_vest_violation",
                "severity": "high",
                "message": "Person detected without safety vest",
                "camera_id": camera_id,
                "detection": detection,
                "timestamp": ts,
            })
        elif class_name == "person":
            person_detections.append(detection)

    results["helmet_locations"] = helmet_locations
    results["safety_vest_locations"] = safety_vest_locations

    # Inferred violations (เหมือน main API)
    person_proxies = list(person_detections)
    if not person_proxies and results["safety_vest_detected"] and not results["helmet_detected"]:
        for v in ppe_detections:
            if v.get("class_name") == "safety_vest":
                person_proxies.append(v)
                break
    if person_proxies:
        if not results["helmet_detected"] and not any(v["type"] == "helmet_violation" for v in results["violations"]):
            results["violations"].append({
                "type": "helmet_violation",
                "severity": "medium",
                "message": "Person detected without helmet (Inferred)",
                "camera_id": camera_id,
                "detection": person_proxies[0],
                "timestamp": ts,
                "is_inferred": True,
            })
        if person_detections and not results["safety_vest_detected"] and not any(v["type"] == "safety_vest_violation" for v in results["violations"]):
            results["violations"].append({
                "type": "safety_vest_violation",
                "severity": "medium",
                "message": "Person detected without safety vest (Inferred)",
                "camera_id": camera_id,
                "detection": person_detections[0],
                "timestamp": ts,
                "is_inferred": True,
            })

    if not results["violations"]:
        results["compliance_status"] = "compliant"
    elif results["helmet_detected"] or results["safety_vest_detected"]:
        results["compliance_status"] = "partial"
    return results
