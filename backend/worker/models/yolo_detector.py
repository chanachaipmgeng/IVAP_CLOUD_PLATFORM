"""
Ultralytics YOLO wrapper (PyTorch). When the installed Torch wheel lacks the host GPU's
compute capability, ``model_cache.acquire_yolo`` resolves the device via ``torch_device.effective_yolo_device``.
For GPU inference without compatible Torch, a future option is ONNX + onnxruntime-gpu.
"""

import logging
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

    def predict(
        self,
        frame: np.ndarray,
        *,
        conf: float | None = None,
        iou: float | None = None,
    ) -> list[dict[str, Any]]:
        if self._model is None:
            raise RuntimeError("Model not loaded. Call load() first.")

        results = self._model.predict(
            frame,
            conf=self._confidence if conf is None else conf,
            iou=self._nms_threshold if iou is None else iou,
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

    def predict_batch(
        self,
        frames: list[np.ndarray],
        *,
        conf: float | None = None,
        iou: float | None = None,
    ) -> list[list[dict[str, Any]]]:
        if self._model is None:
            raise RuntimeError("Model not loaded. Call load() first.")
            
        if not frames:
            return []

        results = self._model.predict(
            frames,
            conf=self._confidence if conf is None else conf,
            iou=self._nms_threshold if iou is None else iou,
            verbose=False,
        )

        batch_detections = []
        for result in results:
            detections = []
            boxes = result.boxes
            if boxes is not None:
                for i in range(len(boxes)):
                    xyxy = boxes.xyxy[i].cpu().numpy()
                    c = float(boxes.conf[i].cpu().numpy())
                    cls = int(boxes.cls[i].cpu().numpy())
                    label = result.names.get(cls, str(cls))

                    detections.append({
                        "bbox": xyxy.tolist(),
                        "confidence": c,
                        "label": label,
                        "class_id": cls,
                    })
            batch_detections.append(detections)

        return batch_detections

    def unload(self) -> None:
        self._model = None
        logger.info("YOLO model unloaded")
