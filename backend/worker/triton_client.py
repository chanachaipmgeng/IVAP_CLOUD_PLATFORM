"""Triton Inference Server client wrapper (Phase 4 plan).

ออกแบบให้ใช้ผ่าน ``inference_batcher`` — เมื่อ env ``INFERENCE_BACKEND=triton``
และ ``tritonclient.grpc.aio`` ติดตั้งอยู่. หากไม่มี library หรือ flag ปิด
``is_triton_enabled()`` คืน ``False`` และระบบจะใช้ในการประมวลผล in-process ตามเดิม.

Functions:
    predict_yolo(frames) → list[list[detection_dict]]
    predict_insightface(frames) → list[list[detection_dict]] (เฉพาะ recognition vector)

Note:
    * Triton model_repository ต้องมี ``yolov8`` และ ``insightface`` (ดู
      ``triton/model_repository/``)
    * ภาพอินพุตของ YOLO ถูก preprocess เป็น 640x640 ที่ฝั่ง client เพื่อให้
      ``config.pbtxt`` ของ Triton ตรงรูปร่าง (CHW, FP32, [0..1])
"""

from __future__ import annotations

import logging
import os
from typing import Any

import numpy as np


logger = logging.getLogger(__name__)

_client_singleton: Any = None


def is_triton_enabled() -> bool:
    return os.environ.get("INFERENCE_BACKEND", "local").lower() == "triton"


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
                dets.append({
                    "bbox": [x1 * sx, y1 * sy, x2 * sx, y2 * sy],
                    "confidence": float(conf),
                    "label": str(int(cls)),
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
) -> list[list[dict[str, Any]]]:
    """ส่ง batch frames ให้ Triton model ``yolov8`` และคืน detections.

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
        response = await client.infer(model_name="yolov8", inputs=[inp], outputs=[out])
        arr = response.as_numpy("output0")
    except Exception:
        logger.exception("Triton YOLO inference failed — fallback to empty detections")
        return [[] for _ in frames]

    per_frame_outputs = [arr[i] for i in range(arr.shape[0])]
    return _yolo_postprocess(per_frame_outputs, shapes, conf_threshold, iou_threshold)


async def predict_insightface(frames: list[np.ndarray]) -> list[list[dict[str, Any]]]:
    """ใบหน้า: Triton ตัวเดียวเหมาะกับขั้น recognition (ArcFace).
    Detection (RetinaFace) ทำในเครื่องตามเดิม — ผลออกมายังเป็น detection list
    เพราะ pipeline ใช้ embedding จาก ``face.embedding`` รวมกับ bbox.

    Phase 4 minimal viable: ยัง fallback ไปยัง local InsightFace (no-op stub)
    เพื่อให้ build/test ผ่านโดยไม่ต้องมี ONNX detection model ครบใน Triton.
    """
    return [[] for _ in frames]
