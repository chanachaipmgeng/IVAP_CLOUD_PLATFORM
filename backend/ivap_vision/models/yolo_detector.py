"""
Ultralytics YOLO wrapper (PyTorch). When the installed Torch wheel lacks the host GPU's
compute capability, ``model_cache.acquire_yolo`` resolves the device via ``torch_device.effective_yolo_device``.
For GPU inference without compatible Torch, a future option is ONNX + onnxruntime-gpu.

Optional cutover: when ``AI_CORE_VISION_URL`` (or ``AI_CORE_MGMT_URL``) + ``AI_CORE_API_KEY``
are set and tracking is off, ``predict`` / ``predict_batch`` call ai-core ``apps/vision``
and fail closed on error unless AI_CORE_DIRECT_FALLBACK=true. Tracking
(``model.track``) stays local because core detect has no track ids.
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
        # Phase 3.4 — object tracker hook; the adapter / pipeline_runner can
        # toggle this on per cascade row, and the detector switches from
        # ``predict()`` to Ultralytics' ``model.track()`` so detections carry
        # a stable ``track_id`` that the custom_logic plug-ins can use.
        self._tracker_yaml: str | None = None

    def load(self) -> None:
        from ultralytics import YOLO

        path = self._model_path or "yolov8n.pt"
        logger.info("Loading YOLO model from %s on %s", path, self._device)
        self._model = YOLO(path)
        self._model.to(self._device)
        logger.info("YOLO model loaded successfully")

    @property
    def model_path(self) -> str | None:
        """Weight path ที่ใช้โหลด (None = default yolov8n.pt) — ใช้ตัดสิน Triton routing."""
        return self._model_path

    @property
    def tracking_enabled(self) -> bool:
        return self._tracker_yaml is not None

    @property
    def names(self) -> dict[int, str]:
        """class_id → label name ของโมเดลที่โหลดแล้ว (ว่างถ้ายังไม่ load)."""
        try:
            names = getattr(self._model, "names", None)
            return dict(names) if names else {}
        except Exception:
            return {}

    def enable_tracking(self, tracker_yaml: str | None = "bytetrack.yaml") -> None:
        """Phase 3.4 — Switch ``predict`` over to Ultralytics ``model.track``.

        ``tracker_yaml`` accepts the names Ultralytics ships out of the box
        (``"bytetrack.yaml"`` / ``"botsort.yaml"``). Passing ``None`` disables
        tracking and reverts to plain ``predict``.
        """
        self._tracker_yaml = tracker_yaml

    @staticmethod
    def _track_id_from_box(box, idx: int) -> int | None:
        try:
            ids = getattr(box, "id", None)
            if ids is None:
                return None
            return int(ids[idx].cpu().numpy())
        except Exception:
            return None

    def _model_id(self) -> str:
        from ivap_vision.ai_core_vision import model_id_from_path

        return model_id_from_path(self._model_path)

    @staticmethod
    def _encode_jpeg(frame: np.ndarray) -> bytes | None:
        import cv2

        ok, buf = cv2.imencode(".jpg", frame)
        if not ok:
            return None
        return buf.tobytes()

    def _try_remote(
        self,
        frames: list[np.ndarray],
        *,
        conf: float | None,
        iou: float | None,
    ) -> list[list[dict[str, Any]]] | None:
        if self._tracker_yaml:
            return None
        try:
            from ivap_vision.ai_core_vision import (
                ai_core_vision_enabled,
                vision_detect,
                vision_detect_batch,
            )
        except Exception:  # noqa: BLE001
            return None
        if not ai_core_vision_enabled():
            return None

        conf_v = self._confidence if conf is None else float(conf)
        iou_v = self._nms_threshold if iou is None else float(iou)
        mid = self._model_id()
        images: list[bytes] = []
        for frame in frames:
            encoded = self._encode_jpeg(frame)
            if encoded is None:
                return None
            images.append(encoded)

        if len(images) == 1:
            payload = vision_detect(
                images[0],
                model_id=mid,
                confidence=conf_v,
                iou=iou_v,
            )
            if payload is None:
                return None
            return [list(payload.get("detections") or [])]

        batch = vision_detect_batch(
            images,
            model_id=mid,
            confidence=conf_v,
            iou=iou_v,
        )
        return batch

    def _predict_local(
        self,
        frame: np.ndarray,
        *,
        conf: float | None = None,
        iou: float | None = None,
    ) -> list[dict[str, Any]]:
        if self._model is None:
            raise RuntimeError("Model not loaded. Call load() first.")

        if self._tracker_yaml:
            results = self._model.track(
                frame,
                conf=self._confidence if conf is None else conf,
                iou=self._nms_threshold if iou is None else iou,
                persist=True,
                tracker=self._tracker_yaml,
                verbose=False,
            )
        else:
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
                conf_v = float(boxes.conf[i].cpu().numpy())
                cls = int(boxes.cls[i].cpu().numpy())
                label = result.names.get(cls, str(cls))

                det = {
                    "bbox": xyxy.tolist(),
                    "confidence": conf_v,
                    "label": label,
                    "class_id": cls,
                }
                track_id = self._track_id_from_box(boxes, i)
                if track_id is not None:
                    det["track_id"] = track_id
                detections.append(det)

        return detections

    def predict(
        self,
        frame: np.ndarray,
        *,
        conf: float | None = None,
        iou: float | None = None,
    ) -> list[dict[str, Any]]:
        remote = self._try_remote([frame], conf=conf, iou=iou)
        if remote is not None:
            return remote[0]
        if not self._tracker_yaml:
            try:
                from ivap_vision.ai_core_cutover import ai_core_direct_fallback
                from ivap_vision.ai_core_vision import ai_core_vision_enabled

                if ai_core_vision_enabled() and not ai_core_direct_fallback():
                    return []
            except Exception:  # noqa: BLE001
                pass
        return self._predict_local(frame, conf=conf, iou=iou)

    def predict_batch(
        self,
        frames: list[np.ndarray],
        *,
        conf: float | None = None,
        iou: float | None = None,
    ) -> list[list[dict[str, Any]]]:
        if not frames:
            return []

        # Phase 3.4 — tracking can't be batched (it needs sequential frames per
        # camera). Fall back to per-frame ``predict`` so track_id is preserved.
        if self._tracker_yaml:
            return [self.predict(f, conf=conf, iou=iou) for f in frames]

        remote = self._try_remote(frames, conf=conf, iou=iou)
        if remote is not None:
            return remote
        try:
            from ivap_vision.ai_core_cutover import ai_core_direct_fallback
            from ivap_vision.ai_core_vision import ai_core_vision_enabled

            if ai_core_vision_enabled() and not ai_core_direct_fallback():
                return [[] for _ in frames]
        except Exception:  # noqa: BLE001
            pass

        if self._model is None:
            raise RuntimeError("Model not loaded. Call load() first.")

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

                    detections.append(
                        {
                            "bbox": xyxy.tolist(),
                            "confidence": c,
                            "label": label,
                            "class_id": cls,
                        }
                    )
            batch_detections.append(detections)

        return batch_detections

    def unload(self) -> None:
        self._model = None
        logger.info("YOLO model unloaded")
