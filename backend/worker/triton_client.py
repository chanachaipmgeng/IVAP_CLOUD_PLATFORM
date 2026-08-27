"""Triton Inference Server client wrapper (Phase 4 plan).

ออกแบบให้ใช้ผ่าน ``inference_batcher`` — เมื่อ env ``INFERENCE_BACKEND=triton``
และ ``tritonclient.grpc.aio`` ติดตั้งอยู่. หากไม่มี library หรือ flag ปิด
``is_triton_enabled()`` คืน ``False`` และระบบจะใช้ในการประมวลผล in-process ตามเดิม.

Functions:
    predict_yolo(frames) → list[list[detection_dict]]  (async — ใช้จาก inference_batcher)
    predict_face_embeddings_sync(crops) → (N, 512) embeddings | None
        (sync — เรียกจาก FaceRecognizer ภายใน worker thread; detection ทำ local
        แล้วส่งเฉพาะ aligned 112x112 crops ให้ Triton ``insightface`` ซึ่งทำ
        dynamic batching ข้าม worker ทุกตัว)

Note:
    * Triton model_repository ต้องมี ``yolov8`` และ ``insightface`` (ดู
      ``triton/model_repository/``)
    * ภาพอินพุตของ YOLO ถูก preprocess เป็น 640x640 ที่ฝั่ง client เพื่อให้
      ``config.pbtxt`` ของ Triton ตรงรูปร่าง (CHW, FP32, [0..1])
"""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any

import numpy as np


logger = logging.getLogger(__name__)

_client_singleton: Any = None


def is_triton_enabled() -> bool:
    return os.environ.get("INFERENCE_BACKEND", "local").lower() == "triton"


def _yolo_weight_allowlist() -> set[str]:
    """Basenames allowed on Triton.

    Prefer ``TRITON_YOLO_WEIGHTS`` (comma-separated). Fall back to single
    ``TRITON_YOLO_WEIGHT`` (default ``yolov8n.pt``) for backwards compatibility.
    """
    multi = os.environ.get("TRITON_YOLO_WEIGHTS", "").strip()
    if multi:
        return {os.path.basename(w.strip()) for w in multi.split(",") if w.strip()}
    return {os.path.basename(os.environ.get("TRITON_YOLO_WEIGHT", "yolov8n.pt"))}


def yolo_eligible(model_path: str | None, tracking_enabled: bool) -> bool:
    """Route YOLO to Triton only for allowlisted weights without tracking.

    Platform PPE (e.g. ``ivap_th_ppe_core_v1.pt``) can be included via
    ``TRITON_YOLO_WEIGHTS`` after exporting a matching Triton model repo
    (see ``triton_yolo_model_name`` / ``export_to_triton.py``).
    """
    if tracking_enabled:
        return False
    actual = os.path.basename(model_path or "yolov8n.pt")
    return actual in _yolo_weight_allowlist()


def triton_yolo_model_name(model_path: str | None) -> str:
    """Map weight basename → Triton model repository name.

    Default COCO weight (``TRITON_YOLO_WEIGHT`` / yolov8n) → ``yolov8``.
    Other allowlisted weights → file stem (e.g. ``ivap_th_ppe_core_v1.pt`` →
    ``ivap_th_ppe_core_v1``).
    """
    actual = os.path.basename(model_path or "yolov8n.pt")
    default_weight = os.path.basename(os.environ.get("TRITON_YOLO_WEIGHT", "yolov8n.pt"))
    if actual == default_weight or actual == "yolov8n.pt":
        return "yolov8"
    stem, _ = os.path.splitext(actual)
    return stem or "yolov8"


def _triton_url() -> str:
    return os.environ.get("TRITON_URL", "triton:8001")


async def _get_client() -> Any:
    global _client_singleton
    if _client_singleton is not None:
        return _client_singleton
    try:
        import tritonclient.grpc.aio as grpcclient  # type: ignore
    except Exception as e:
        logger.warning("tritonclient not installed: %s — disable Triton backend", e)
        return None

    try:
        client = grpcclient.InferenceServerClient(url=_triton_url(), verbose=False)
        await client.is_server_ready()
        _client_singleton = client
        logger.info("Triton client connected (url=%s)", _triton_url())
        return client
    except Exception as e:
        logger.warning("Triton not ready at %s: %s — fallback to local inference", _triton_url(), e)
        return None


def _yolo_preprocess(frames: list[np.ndarray]) -> np.ndarray:
    """Resize + normalize frames เป็น NCHW float32 ตาม config.pbtxt (3x640x640)."""
    import cv2

    out = np.empty((len(frames), 3, 640, 640), dtype=np.float32)
    for i, f in enumerate(frames):
        img = cv2.resize(f, (640, 640))
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img = img.astype(np.float32) / 255.0
        out[i] = np.transpose(img, (2, 0, 1))
    return out


def _yolo_postprocess(
    raw_outputs: list[np.ndarray], orig_shapes: list[tuple[int, int]],
    conf_threshold: float, iou_threshold: float,
    names: dict[int, str] | None = None,
) -> list[list[dict[str, Any]]]:
    """แปลง raw ONNX output เป็น detection list ในรูปแบบเดียวกับ YOLODetector.predict.

    หมายเหตุ: post-processing ของ YOLOv8 ONNX (NMS + descale) เป็นโค้ดซับซ้อน
    เพื่อให้ Phase 4 deploy แบบ progressive เราใช้ Ultralytics utility ในการ decode —
    ถ้า ultralytics ไม่อยู่ก็คืน [] (เป็น noop fallback).
    """
    try:
        import torch
        from ultralytics.utils import ops  # type: ignore
    except Exception:
        return [[] for _ in raw_outputs]

    results: list[list[dict[str, Any]]] = []
    for arr, (h0, w0) in zip(raw_outputs, orig_shapes, strict=False):
        try:
            t = torch.from_numpy(arr).unsqueeze(0)  # [1, N, ...]
            preds = ops.non_max_suppression(
                t, conf_thres=conf_threshold, iou_thres=iou_threshold,
            )
            dets: list[dict[str, Any]] = []
            for p in preds[0].tolist():
                x1, y1, x2, y2, conf, cls = p
                # rescale จาก 640x640 → ขนาดเฟรมเดิม
                sx = w0 / 640.0
                sy = h0 / 640.0
                class_id = int(cls)
                dets.append({
                    "bbox": [x1 * sx, y1 * sy, x2 * sx, y2 * sy],
                    "confidence": float(conf),
                    # ชื่อ label ต้องตรงกับ local YOLODetector — cascade/preset
                    # match ด้วยชื่อ ("person", "helmet", ...) ไม่ใช่เลข class
                    "label": (names or {}).get(class_id, str(class_id)),
                    "class_id": class_id,
                })
            results.append(dets)
        except Exception:
            logger.exception("YOLO Triton post-processing failed for one frame")
            results.append([])
    return results


async def predict_yolo(
    frames: list[np.ndarray], *,
    conf_threshold: float = 0.25,
    iou_threshold: float = 0.45,
    names: dict[int, str] | None = None,
    model_name: str = "yolov8",
) -> list[list[dict[str, Any]]]:
    """ส่ง batch frames ให้ Triton YOLO model และคืน detections.

    คืน ``[]`` ทุก frame ถ้า client ไม่พร้อม — caller (inference_batcher) ควร
    fallback ไปยัง local model.
    """
    client = await _get_client()
    if client is None:
        return [[] for _ in frames]

    try:
        import tritonclient.grpc.aio as grpcclient  # type: ignore
    except Exception:
        return [[] for _ in frames]

    if not frames:
        return []

    batch = _yolo_preprocess(frames)
    shapes = [(f.shape[0], f.shape[1]) for f in frames]
    try:
        inp = grpcclient.InferInput("images", list(batch.shape), "FP32")
        inp.set_data_from_numpy(batch)
        out = grpcclient.InferRequestedOutput("output0")
        response = await client.infer(model_name=model_name, inputs=[inp], outputs=[out])
        arr = response.as_numpy("output0")
    except Exception:
        logger.exception(
            "Triton YOLO inference failed (model=%s) — fallback to empty detections",
            model_name,
        )
        return [[] for _ in frames]

    per_frame_outputs = [arr[i] for i in range(arr.shape[0])]
    return _yolo_postprocess(per_frame_outputs, shapes, conf_threshold, iou_threshold, names)


# ── Face recognition (ArcFace w600k_r50) — sync path ──────────────────────
# FaceRecognizer รันใน worker thread (asyncio.to_thread + per-instance lock)
# จึงใช้ sync gRPC client แทน grpc.aio. Input/output names ตรงกับ
# triton/model_repository/insightface/config.pbtxt (w600k_r50.onnx จาก buffalo_l).

FACE_MODEL_NAME = os.environ.get("TRITON_FACE_MODEL", "insightface")
_FACE_INPUT_NAME = "input.1"
_FACE_OUTPUT_NAME = "683"
# ArcFaceONNX ของ buffalo_l: input_mean = input_std = 127.5, swapRB (BGR→RGB)
_FACE_INPUT_MEAN = 127.5
_FACE_INPUT_STD = 127.5
_FACE_INPUT_SIZE = (112, 112)
_FACE_RETRY_COOLDOWN_SECONDS = 30.0

_sync_lock = threading.Lock()
_sync_client: Any = None
_sync_failed_until = 0.0


def _get_sync_client() -> Any:
    """คืน sync gRPC client ที่เชื่อมแล้ว หรือ None (พร้อม cooldown กัน retry ถี่)."""
    global _sync_client, _sync_failed_until
    with _sync_lock:
        if _sync_client is not None:
            return _sync_client
        if time.monotonic() < _sync_failed_until:
            return None
        try:
            import tritonclient.grpc as grpcclient  # type: ignore
        except Exception as e:
            logger.warning("tritonclient not installed: %s — disable Triton face path", e)
            _sync_failed_until = time.monotonic() + _FACE_RETRY_COOLDOWN_SECONDS
            return None
        try:
            client = grpcclient.InferenceServerClient(url=_triton_url(), verbose=False)
            if not client.is_server_ready():
                raise RuntimeError("Triton server not ready")
            _sync_client = client
            logger.info("Triton sync client connected (url=%s)", _triton_url())
            return client
        except Exception as e:
            logger.warning(
                "Triton not ready at %s: %s — face path falls back to local for %ss",
                _triton_url(), e, _FACE_RETRY_COOLDOWN_SECONDS,
            )
            _sync_failed_until = time.monotonic() + _FACE_RETRY_COOLDOWN_SECONDS
            return None


def face_embed_blob(crops: list[np.ndarray]) -> np.ndarray:
    """Preprocess ตรงกับ ``ArcFaceONNX.get_feat`` — blobFromImages (NCHW FP32, swapRB)."""
    import cv2

    return cv2.dnn.blobFromImages(
        crops,
        1.0 / _FACE_INPUT_STD,
        _FACE_INPUT_SIZE,
        (_FACE_INPUT_MEAN, _FACE_INPUT_MEAN, _FACE_INPUT_MEAN),
        swapRB=True,
    )


def predict_face_embeddings_sync(crops: list[np.ndarray]) -> np.ndarray | None:
    """ส่ง aligned 112x112 BGR crops ให้ Triton ``insightface`` → (N, 512) embeddings.

    คืน ``None`` เมื่อ flag ปิด / client ไม่พร้อม / infer ล้มเหลว — caller
    (:class:`worker.models.face_recognizer.FaceRecognizer`) ต้อง fallback ไปใช้
    recognition model ในเครื่องเอง.
    """
    global _sync_client, _sync_failed_until
    if not is_triton_enabled() or not crops:
        return None
    client = _get_sync_client()
    if client is None:
        return None
    try:
        import tritonclient.grpc as grpcclient  # type: ignore

        blob = face_embed_blob(crops)
        inp = grpcclient.InferInput(_FACE_INPUT_NAME, list(blob.shape), "FP32")
        inp.set_data_from_numpy(blob)
        out = grpcclient.InferRequestedOutput(_FACE_OUTPUT_NAME)
        response = client.infer(model_name=FACE_MODEL_NAME, inputs=[inp], outputs=[out])
        arr = response.as_numpy(_FACE_OUTPUT_NAME)
        if arr is None or arr.shape[0] != len(crops):
            logger.warning(
                "Triton face embed returned unexpected shape %s for %d crops",
                None if arr is None else arr.shape, len(crops),
            )
            return None
        return arr
    except Exception:
        logger.exception("Triton face embedding failed — fallback to local rec model")
        with _sync_lock:
            _sync_client = None
            _sync_failed_until = time.monotonic() + _FACE_RETRY_COOLDOWN_SECONDS
        return None
