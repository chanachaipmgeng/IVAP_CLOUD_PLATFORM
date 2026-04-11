import asyncio
import json
import logging
import os
import time
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import cv2
import numpy as np
import redis.asyncio as aioredis

from worker.config import get_worker_settings
from worker.models.yolo_detector import YOLODetector
from worker.models.face_recognizer import FaceRecognizer
from worker.utils import draw_bounding_boxes, frame_to_bytes, should_trigger_event, FPSLimiter

logger = logging.getLogger(__name__)

STREAM_CHANNEL_PREFIX = "ai_vision:stream:"
EVENT_CHANNEL = "ai_vision:events"


def _load_model(model_type: str, model_path: str | None, ai_config: dict | None):
    settings = get_worker_settings()
    confidence = settings.DEFAULT_CONFIDENCE_THRESHOLD
    nms = settings.DEFAULT_NMS_THRESHOLD

    if ai_config:
        confidence = ai_config.get("confidence_threshold", confidence)
        nms = ai_config.get("nms_threshold", nms)

    if model_type in ("yolov8", "yolo", "object_detection"):
        detector = YOLODetector(
            model_path=model_path,
            confidence=confidence,
            nms_threshold=nms,
        )
        detector.load()
        return detector
    elif model_type in ("insightface", "face_recognition", "face"):
        recognizer = FaceRecognizer(model_path=model_path)
        recognizer.load()
        return recognizer
    else:
        raise ValueError(f"Unknown model type: {model_type}")


async def run_pipeline(
    task: dict[str, Any],
    redis_client: aioredis.Redis,
    stop_event: asyncio.Event,
) -> None:
    pipeline_id = task["pipeline_id"]
    rtsp_url = task.get("camera_stream_url") or task.get("camera_rtsp_url", "")
    model_type = task.get("model_type", "yolov8")
    model_path = task.get("model_path")
    ai_config = task.get("ai_config") or {}

    logger.info("Starting pipeline %s — camera: %s, model: %s", pipeline_id, rtsp_url, model_type)

    model = _load_model(model_type, model_path, ai_config)

    cap = cv2.VideoCapture(rtsp_url)
    if not cap.isOpened():
        logger.error("Failed to open RTSP stream: %s", rtsp_url)
        return

    target_fps = ai_config.get("target_fps", 15)
    fps_limiter = FPSLimiter(target_fps)
    stream_channel = f"{STREAM_CHANNEL_PREFIX}{pipeline_id}"
    frame_count = 0
    error_count = 0

    try:
        while not stop_event.is_set():
            ret, frame = cap.read()
            if not ret:
                error_count += 1
                if error_count > 30:
                    logger.error("Too many read errors for pipeline %s, stopping", pipeline_id)
                    break
                await asyncio.sleep(0.1)
                continue

            error_count = 0

            if not fps_limiter.should_process():
                continue

            try:
                detections = model.predict(frame)
            except Exception:
                logger.exception("Inference error on pipeline %s", pipeline_id)
                continue

            annotated = draw_bounding_boxes(frame, detections)
            frame_bytes = frame_to_bytes(annotated)

            await redis_client.publish(stream_channel, frame_bytes)
            frame_count += 1

            if should_trigger_event(detections, ai_config):
                snapshot_url = None
                clip_url = None

                snapshots_dir = os.environ.get("SNAPSHOTS_DIR", "/app/snapshots")
                os.makedirs(snapshots_dir, exist_ok=True)
                snap_filename = f"{pipeline_id}_{uuid4().hex[:8]}.jpg"
                snap_path = os.path.join(snapshots_dir, snap_filename)
                cv2.imwrite(snap_path, annotated)
                snapshot_url = f"/snapshots/{snap_filename}"

                clips_dir = os.environ.get("CLIPS_DIR", "/app/clips")
                os.makedirs(clips_dir, exist_ok=True)
                clip_filename = f"{pipeline_id}_{uuid4().hex[:8]}.mp4"
                clip_path = os.path.join(clips_dir, clip_filename)
                try:
                    h, w = frame.shape[:2]
                    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
                    writer = cv2.VideoWriter(clip_path, fourcc, 10.0, (w, h))
                    writer.write(annotated)
                    writer.release()
                    clip_url = f"/clips/{clip_filename}"
                except Exception:
                    logger.warning("Failed to write video clip for pipeline %s", pipeline_id)

                event_payload = {
                    "pipeline_id": pipeline_id,
                    "company_id": task.get("company_id"),
                    "event_type": f"{model_type}_detection",
                    "payload": {
                        "detections": detections,
                        "frame_number": frame_count,
                    },
                    "confidence": max(
                        (d.get("confidence", 0) for d in detections), default=0
                    ),
                    "snapshot_url": snapshot_url,
                    "clip_url": clip_url,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                await redis_client.publish(EVENT_CHANNEL, json.dumps(event_payload))

            await asyncio.sleep(0)

    except asyncio.CancelledError:
        logger.info("Pipeline %s cancelled", pipeline_id)
    finally:
        cap.release()
        if hasattr(model, "unload"):
            model.unload()
        logger.info("Pipeline %s stopped after %d frames", pipeline_id, frame_count)
