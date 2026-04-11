import logging
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


class YOLODetector:
    def __init__(
        self,
        model_path: str | None = None,
        confidence: float = 0.5,
        nms_threshold: float = 0.4,
        device: str = "cuda:0",
    ):
        self._confidence = confidence
        self._nms_threshold = nms_threshold
        self._device = device
        self._model = None
        self._model_path = model_path

    def load(self) -> None:
        from ultralytics import YOLO

        path = self._model_path or "yolov8n.pt"
        logger.info("Loading YOLO model from %s on %s", path, self._device)
        self._model = YOLO(path)
        self._model.to(self._device)
        logger.info("YOLO model loaded successfully")

    def predict(self, frame: np.ndarray) -> list[dict[str, Any]]:
        if self._model is None:
            raise RuntimeError("Model not loaded. Call load() first.")

        results = self._model.predict(
            frame,
            conf=self._confidence,
            iou=self._nms_threshold,
            verbose=False,
        )

        detections = []
        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue
            for i in range(len(boxes)):
                xyxy = boxes.xyxy[i].cpu().numpy()
                conf = float(boxes.conf[i].cpu().numpy())
                cls = int(boxes.cls[i].cpu().numpy())
                label = result.names.get(cls, str(cls))

                detections.append({
                    "bbox": xyxy.tolist(),
                    "confidence": conf,
                    "label": label,
                    "class_id": cls,
                })

        return detections

    def unload(self) -> None:
        self._model = None
        logger.info("YOLO model unloaded")
