"""Phase 3.1 — YOLOv8 detection / pose adapter.

Wraps the existing :class:`worker.models.yolo_detector.YOLODetector` (and its
shared ``model_cache.acquire_yolo`` reference-counting) behind the adapter
ABC, so :func:`worker.pipeline_runner._load_single_model` can drop its
``if model_type in (...)`` chain. Pose / segmentation reuse the same detector
because Ultralytics returns keypoints / masks alongside boxes on the same
``results`` object — downstream code already pulls bbox + label, and the
adapter is the single seam where richer fields can be added per model_type
later (see Phase 3.4 tracker integration).
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np

from ivap_vision.model_cache import acquire_yolo
from ivap_vision.model_path_utils import resolve_model_path

from .base import AdapterDescriptor, BaseInferenceAdapter, register_adapter

logger = logging.getLogger(__name__)


@register_adapter(
    "yolov8",
    "yolo",
    "object_detection",
    "yolov8_pose",
    "yolov8_seg",
    descriptors=(
        AdapterDescriptor(
            code="yolov8",
            label="YOLOv8 — Object detection",
            file_extensions=(".pt", ".onnx", ".engine"),
            default_config={"confidence_threshold": 0.5, "nms_threshold": 0.45},
            description="Ultralytics YOLOv8 single-stage detector (also used for pose / segmentation).",
        ),
        AdapterDescriptor(
            code="yolov8_pose",
            label="YOLOv8 — Pose",
            file_extensions=(".pt",),
            default_config={"confidence_threshold": 0.5},
            description="Ultralytics YOLOv8 pose model (17-keypoint COCO topology).",
        ),
        AdapterDescriptor(
            code="yolov8_seg",
            label="YOLOv8 — Segmentation",
            file_extensions=(".pt",),
            default_config={"confidence_threshold": 0.5},
            description="Ultralytics YOLOv8 instance segmentation model.",
        ),
    ),
)
class YOLODetectionAdapter(BaseInferenceAdapter):
    """Ultralytics YOLOv8 family adapter (detection / pose / segmentation)."""

    def load(self) -> None:
        if self._model is not None:
            return
        resolved = resolve_model_path(self._model_path)
        if resolved != self._model_path and self._model_path:
            logger.info("Resolved model path %s -> %s", self._model_path, resolved)
        det, rel = acquire_yolo(self._device, resolved)
        self._model = det
        self._release = rel
        # Phase 3.4 — opt-in tracker. Accepts either ``tracker: "bytetrack"`` /
        # ``"botsort"`` / explicit yaml filename, or the legacy boolean.
        tracker_cfg = self._config.get("tracker")
        if tracker_cfg:
            yaml_name = self._resolve_tracker_yaml(tracker_cfg)
            if yaml_name and hasattr(det, "enable_tracking"):
                det.enable_tracking(yaml_name)
                logger.info("YOLODetectionAdapter: enabled tracker %s", yaml_name)

    @staticmethod
    def _resolve_tracker_yaml(value: object) -> str | None:
        if value is True:
            return "bytetrack.yaml"
        if isinstance(value, str):
            v = value.strip().lower()
            if v in ("", "off", "none", "false"):
                return None
            if v in ("bytetrack", "byte_track"):
                return "bytetrack.yaml"
            if v in ("botsort", "bot_sort", "bot-sort"):
                return "botsort.yaml"
            if v.endswith(".yaml"):
                return value.strip()
            return "bytetrack.yaml"
        return None

    def predict(self, frame: np.ndarray) -> list[dict[str, Any]]:
        if self._model is None:
            self.load()
        conf = self._config.get("confidence", self._config.get("confidence_threshold"))
        iou = self._config.get("nms_threshold")
        return self._model.predict(frame, conf=conf, iou=iou)

    def predict_batch(self, frames: list[np.ndarray]) -> list[list[dict[str, Any]]]:
        if not frames:
            return []
        if self._model is None:
            self.load()
        conf = self._config.get("confidence", self._config.get("confidence_threshold"))
        iou = self._config.get("nms_threshold")
        return self._model.predict_batch(frames, conf=conf, iou=iou)
