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

from app.utils.browser_feed import parse_browser_feed_id

from worker.config import get_worker_settings
from worker.face_matcher import match_face, match_face_async
from worker.models.yolo_detector import YOLODetector
from worker.models.face_recognizer import FaceRecognizer
from worker.utils import (
    crop_frame_around_bbox,
    derive_non_face_event_type,
    draw_bounding_boxes,
    filter_detections_by_roi,
    frame_to_bytes,
    offset_detection_bboxes,
    pick_best_bbox_for_crop,
    should_trigger_event,
    is_within_schedule,
    FPSLimiter,
    FrameRingBuffer,
    write_clip,
)

logger = logging.getLogger(__name__)

STREAM_CHANNEL_PREFIX = "ai_vision:stream:"
EVENT_CHANNEL = "ai_vision:events"
BROWSER_INGEST_QUEUE_PREFIX = "ai_vision:browser_ingest:"


def resolve_model_path(model_path: str | None) -> str | None:
    """Map legacy DB paths to the worker volume (Compose: ./models -> MODELS_DIR)."""
    if model_path is None:
        return None
    raw = str(model_path).strip()
    if not raw:
        return None
    settings = get_worker_settings()
    base = settings.MODELS_DIR.rstrip("/")
    if raw.startswith("/models/"):
        rel = raw.removeprefix("/models/").lstrip("/")
        return os.path.join(base, rel) if rel else base
    if raw.startswith("/app/models/") and not raw.startswith(f"{base}/"):
        rel = raw.removeprefix("/app/models/").lstrip("/")
        return os.path.join(base, rel) if rel else base
    return raw


def insightface_bundle_name(model_path: str | None) -> str | None:
    """
    InsightFace ``FaceAnalysis(name=...)`` expects a **bundle name** (e.g. buffalo_l), not a YOLO
    weights path. If DB/UI mistakenly stored ``/models/buffalo_l``, use the basename so the
    library still resolves models via its own cache (e.g. ~/.insightface/models/).
    """
    if model_path is None:
        return None
    raw = str(model_path).strip()
    if not raw:
        return None
    if raw.startswith("/models/") or raw.startswith("/app/models/"):
        leaf = raw.rstrip("/").split("/")[-1]
        return leaf if leaf else None
    if os.path.isabs(raw):
        leaf = os.path.basename(raw.rstrip("/"))
        return leaf if leaf else None
    return raw


def open_video_capture(stream_url: str, protocol: str | None) -> cv2.VideoCapture:
    """Open RTSP/HTTP/file-like sources; ``protocol=file`` uses filesystem path inside the worker."""
    proto = (protocol or "rtsp").lower()
    if proto == "file" or (stream_url.startswith("/") and os.path.isfile(stream_url)):
        cap = cv2.VideoCapture(stream_url, cv2.CAP_FFMPEG)
        if not cap.isOpened():
            cap.release()
            cap = cv2.VideoCapture(stream_url)
        return cap
    if stream_url.startswith(("http://", "https://", "rtsp://")):
        cap = cv2.VideoCapture(stream_url, cv2.CAP_FFMPEG)
        if not cap.isOpened():
            cap.release()
            cap = cv2.VideoCapture(stream_url)
        return cap
    return cv2.VideoCapture(stream_url)


def _load_single_model(
    model_type: str,
    model_path: str | None,
    confidence: float = 0.5,
    nms: float = 0.4,
    device: str | None = None,
):
    settings = get_worker_settings()
    dev = device or settings.WORKER_DEVICE
    resolved = resolve_model_path(model_path)
    if resolved != model_path and model_path:
        logger.info("Resolved model path %s -> %s", model_path, resolved)
    if model_type in ("yolov8", "yolo", "object_detection", "yolov8_pose"):
        detector = YOLODetector(
            model_path=resolved,
            confidence=confidence,
            nms_threshold=nms,
            device=dev,
        )
        detector.load()
        return detector
    elif model_type in ("insightface", "face_recognition", "face"):
        recognizer = FaceRecognizer(
            model_path=insightface_bundle_name(model_path),
            device=dev,
        )
        recognizer.load()
        return recognizer
    elif model_type == "custom_logic":
        return None
    else:
        logger.warning("Unknown model type: %s, skipping", model_type)
        return None


def _load_models(task: dict[str, Any]) -> dict[str, Any]:
    """Load single or multiple models based on ai_config.models[] array."""
    settings = get_worker_settings()
    ai_config = task.get("ai_config") or {}
    models_config = ai_config.get("models")
    dev = settings.WORKER_DEVICE

    if models_config and isinstance(models_config, list):
        loaded = {}
        for mcfg in models_config:
            code = mcfg.get("algorithm_code", mcfg.get("model_type", "unknown"))
            mtype = mcfg.get("model_type", task.get("model_type", "yolov8"))
            mpath = mcfg.get("model_path", task.get("model_path"))
            conf = mcfg.get("confidence", settings.DEFAULT_CONFIDENCE_THRESHOLD)
            nms = mcfg.get("nms_threshold", settings.DEFAULT_NMS_THRESHOLD)
            model = _load_single_model(mtype, mpath, conf, nms, device=dev)
            loaded[code] = {"model": model, "config": mcfg}
        return loaded

    model_type = task.get("model_type", "yolov8")
    confidence = ai_config.get("confidence_threshold", settings.DEFAULT_CONFIDENCE_THRESHOLD)
    nms = ai_config.get("nms_threshold", settings.DEFAULT_NMS_THRESHOLD)
    model = _load_single_model(model_type, task.get("model_path"), confidence, nms, device=dev)
    return {"primary": {"model": model, "config": ai_config}}


async def _run_cascading_inference(
    loaded_models: dict[str, Any],
    frame,
    frame_count: int,
    task: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Run multi-model cascading inference on a single frame."""
    all_detections: list[dict[str, Any]] = []
    codes = list(loaded_models.keys())

    for idx, code in enumerate(codes):
        entry = loaded_models[code]
        model = entry["model"]
        mcfg = entry["config"]

        if model is None:
            continue

        condition = mcfg.get("condition")
        if condition == "run_only_if_person_detected":
            if not any(d.get("label") == "person" for d in all_detections):
                continue

        interval = mcfg.get("interval_frames")
        if interval and frame_count % interval != 0:
            continue

        work_frame = frame
        off_x, off_y = 0.0, 0.0
        if mcfg.get("crop_from_previous") and idx > 0:
            raw_labels = mcfg.get("crop_target_labels")
            if isinstance(raw_labels, list) and raw_labels:
                labels = {str(x).strip() for x in raw_labels if str(x).strip()}
            else:
                labels = {"person"}
            src = mcfg.get("crop_source_algorithm_code")
            if isinstance(src, str) and src.strip():
                pool = [d for d in all_detections if d.get("algorithm_code") == src.strip()]
            else:
                prev = codes[idx - 1]
                pool = [d for d in all_detections if d.get("algorithm_code") == prev]
            bbox = pick_best_bbox_for_crop(pool, labels)
            padding = float(mcfg.get("crop_padding", 0.08))
            fallback = str(mcfg.get("crop_fallback", "full_frame"))
            if bbox is None:
                if fallback == "skip_step":
                    continue
            else:
                cropped, (off_x, off_y) = crop_frame_around_bbox(frame, bbox, padding)
                if cropped is not None and cropped.size > 0 and cropped.shape[0] > 3 and cropped.shape[1] > 3:
                    work_frame = cropped

        try:
            detections = model.predict(work_frame)
            offset_detection_bboxes(detections, off_x, off_y)
            for d in detections:
                d["algorithm_code"] = code
            all_detections.extend(detections)
        except Exception:
            logger.exception("Inference error for algorithm %s", code)

    if task:
        company_id = task.get("company_id")
        settings = get_worker_settings()
        face_threshold = (task.get("ai_config") or {}).get("face_threshold", 0.6)

        for det in all_detections:
            if det.get("label") != "face" or "embedding" not in det:
                continue
            try:
                result = await match_face_async(
                    det["embedding"], company_id,
                    settings.DATABASE_URL, threshold=face_threshold,
                )
                if result:
                    det["matched_user"] = result["full_name"]
                    det["matched_user_id"] = result["user_id"]
                    det["similarity"] = result["similarity"]
                    det["label"] = f"face:{result['full_name']}"
                else:
                    det["matched_user"] = None
                    det["label"] = "face:Unknown"
            except Exception:
                logger.exception("Face matching failed for detection")

    return all_detections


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

    cam_proto = task.get("camera_protocol")
    logger.info(
        "Starting pipeline %s — stream: %s protocol=%s model: %s",
        pipeline_id, rtsp_url, cam_proto, model_type,
    )

    async def _publish_status(status_str: str) -> None:
        try:
            ev = {
                "pipeline_id": pipeline_id,
                "company_id": task.get("company_id"),
                "event_type": status_str,
                "payload": {},
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            await redis_client.publish(EVENT_CHANNEL, json.dumps(ev))
        except Exception as e:
            logger.error("Failed to publish %s event: %s", status_str, e)

    await _publish_status("PIPELINE_STARTED")

    try:
        loaded_models = _load_models(task)
    except Exception:
        logger.exception(
            "Pipeline %s failed to load models (model_path=%s)",
            pipeline_id,
            task.get("model_path"),
        )
        return

    target_fps = ai_config.get("target_fps", 15)
    ai_fps = ai_config.get("ai_fps", 5)  # Run AI at lower FPS to save GPU
    
    clip_pre_seconds = ai_config.get("clip_pre_seconds", 3)
    clip_post_seconds = ai_config.get("clip_post_seconds", 3)
    clip_fps = ai_config.get("clip_fps", 10)
    clip_buffer = FrameRingBuffer(max_seconds=clip_pre_seconds, fps=clip_fps)
    clip_fps_limiter = FPSLimiter(clip_fps)

    stream_fps_limiter = FPSLimiter(target_fps)
    ai_fps_limiter = FPSLimiter(ai_fps)

    event_cooldown = ai_config.get("event_cooldown_seconds", 30)
    last_event_times: dict[str, float] = {}

    stream_channel = f"{STREAM_CHANNEL_PREFIX}{pipeline_id}"
    frame_count = 0
    reconnect_attempts = 0
    max_reconnect_attempts = 10

    cap: cv2.VideoCapture | None = None
    is_browser = (cam_proto or "").lower() == "browser"

    async def _decode_browser_brpop(qkey: str, timeout: int = 1) -> np.ndarray | None:
        br = await redis_client.brpop(qkey, timeout=timeout)
        if br is None:
            return None
        raw = br[1]
        b = raw if isinstance(raw, bytes) else bytes(raw)
        return cv2.imdecode(np.frombuffer(b, dtype=np.uint8), cv2.IMREAD_COLOR)

    try:
        if is_browser:
            feed_id = parse_browser_feed_id(rtsp_url)
            if not feed_id:
                logger.error("Pipeline %s invalid browser stream_url", pipeline_id)
                await _publish_status("PIPELINE_ERROR")
            else:
                qkey = f"{BROWSER_INGEST_QUEUE_PREFIX}{feed_id}"
                logger.info("Pipeline %s browser ingest from %s", pipeline_id, qkey)
                idle_since = time.monotonic()
                last_detections: list[dict[str, Any]] = []
                while not stop_event.is_set():
                    frame = await _decode_browser_brpop(qkey, timeout=1)
                    if frame is None:
                        if time.monotonic() - idle_since > 30:
                            logger.warning(
                                "No browser frames for 30s pipeline %s", pipeline_id
                            )
                            idle_since = time.monotonic()
                        continue
                    idle_since = time.monotonic()

                    if not stream_fps_limiter.should_process():
                        continue

                    ran_ai = False
                    if ai_fps_limiter.should_process() and is_within_schedule(ai_config.get("schedule")):
                        last_detections = await _run_cascading_inference(
                            loaded_models, frame, frame_count, task=task
                        )
                        last_detections = filter_detections_by_roi(
                            last_detections, frame.shape, ai_config
                        )
                        ran_ai = True

                    annotated = draw_bounding_boxes(frame, last_detections)
                    frame_bytes = frame_to_bytes(annotated)

                    if clip_fps_limiter.should_process():
                        clip_buffer.push(annotated.copy())

                    await redis_client.publish(stream_channel, frame_bytes)
                    frame_count += 1

                    if ran_ai and should_trigger_event(last_detections, ai_config):
                        now = time.monotonic()
                        identity_keys = set()
                        for d in last_detections:
                            if (d.get("label") or "").startswith("face"):
                                identity_keys.add(d.get("matched_user_id") or "unknown")
                        if not identity_keys:
                            identity_keys.add("_general")

                        new_identities = {
                            k
                            for k in identity_keys
                            if now - last_event_times.get(k, 0) >= event_cooldown
                        }
                        if not new_identities:
                            await asyncio.sleep(0)
                            continue
                        for k in new_identities:
                            last_event_times[k] = now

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

                        pre_frames = clip_buffer.get_frames()
                        post_frames_needed = int(clip_post_seconds * clip_fps)
                        post_frames: list[np.ndarray] = []

                        for _ in range(post_frames_needed):
                            if stop_event.is_set():
                                break
                            frame_p = await _decode_browser_brpop(qkey, timeout=2)
                            if frame_p is None:
                                break
                            ann_p = draw_bounding_boxes(frame_p, last_detections)
                            post_frames.append(ann_p)
                            await redis_client.publish(
                                stream_channel, frame_to_bytes(ann_p)
                            )
                            await asyncio.sleep(1.0 / clip_fps)

                        all_clip_frames = pre_frames + post_frames
                        if write_clip(all_clip_frames, clip_path, fps=clip_fps):
                            clip_url = f"/clips/{clip_filename}"
                        else:
                            logger.warning(
                                "Failed to write video clip for pipeline %s", pipeline_id
                            )

                        has_face = any(
                            d.get("algorithm_code")
                            in ("insightface", "face_recognition", "face")
                            or (d.get("label") or "").startswith("face")
                            for d in last_detections
                        )
                        evt_type = (
                            "face_recognition"
                            if has_face
                            else derive_non_face_event_type(last_detections, model_type)
                        )

                        clean_dets = [
                            {k: v for k, v in d.items() if k != "embedding"}
                            for d in last_detections
                        ]

                        event_payload = {
                            "pipeline_id": pipeline_id,
                            "company_id": task.get("company_id"),
                            "camera_id": task.get("camera_id"),
                            "event_type": evt_type,
                            "payload": {
                                "detections": clean_dets,
                                "frame_number": frame_count,
                            },
                            "confidence": max(
                                (d.get("confidence", 0) for d in last_detections),
                                default=0,
                            ),
                            "snapshot_url": snapshot_url,
                            "clip_url": clip_url,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                        await redis_client.publish(
                            EVENT_CHANNEL, json.dumps(event_payload)
                        )

                    await asyncio.sleep(0)
        else:
            while not stop_event.is_set():
                cap = open_video_capture(rtsp_url, task.get("camera_protocol"))
                if not cap.isOpened():
                    logger.error("Failed to open video stream: %s", rtsp_url)
                    reconnect_attempts += 1
                    if reconnect_attempts >= max_reconnect_attempts:
                        logger.error(
                            "Max reconnect attempts reached for pipeline %s, stopping",
                            pipeline_id,
                        )
                        await _publish_status("PIPELINE_ERROR")
                        break

                    delay = min(2**reconnect_attempts, 30)
                    logger.info(
                        "Reconnecting pipeline %s in %d seconds...",
                        pipeline_id,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue

                logger.info("Successfully opened stream for pipeline %s", pipeline_id)
                reconnect_attempts = 0
                error_count = 0
                last_detections = []

                # RTSP/RTMP: ลดคิวบัฟเฟอร์ + warm read — OpenCV มักคืน ret=False หลายครั้งก่อน keyframe
                url_l = (rtsp_url or "").lower()
                proto_l = str(task.get("camera_protocol") or "").lower()
                if url_l.startswith(("rtsp://", "rtmp://")) or proto_l in ("rtsp", "rtmp"):
                    try:
                        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    except Exception:
                        pass
                    prime_deadline = time.monotonic() + 10.0
                    while time.monotonic() < prime_deadline and not stop_event.is_set():
                        ret_pr, _fr = cap.read()
                        if ret_pr:
                            break
                        await asyncio.sleep(0.02)

                while not stop_event.is_set():
                    ret, frame = cap.read()
                    if not ret:
                        error_count += 1
                        if error_count > 120:
                            logger.warning(
                                "Too many read errors for pipeline %s, reconnecting...",
                                pipeline_id,
                            )
                            break
                        # RTSP รอ keyframe นานกว่าไฟล์ — โพลถี่ช่วงต้น แล้วค่อยถี่น้อยลง
                        delay = 0.03 if error_count < 90 else 0.1
                        await asyncio.sleep(delay)
                        continue

                    error_count = 0

                    if not stream_fps_limiter.should_process():
                        continue

                    ran_ai = False
                    if ai_fps_limiter.should_process() and is_within_schedule(ai_config.get("schedule")):
                        last_detections = await _run_cascading_inference(
                            loaded_models, frame, frame_count, task=task
                        )
                        last_detections = filter_detections_by_roi(
                            last_detections, frame.shape, ai_config
                        )
                        ran_ai = True

                    annotated = draw_bounding_boxes(frame, last_detections)
                    frame_bytes = frame_to_bytes(annotated)

                    if clip_fps_limiter.should_process():
                        clip_buffer.push(annotated.copy())

                    await redis_client.publish(stream_channel, frame_bytes)
                    frame_count += 1

                    if ran_ai and should_trigger_event(last_detections, ai_config):
                        now = time.monotonic()
                        identity_keys = set()
                        for d in last_detections:
                            if (d.get("label") or "").startswith("face"):
                                identity_keys.add(d.get("matched_user_id") or "unknown")
                        if not identity_keys:
                            identity_keys.add("_general")

                        new_identities = {
                            k
                            for k in identity_keys
                            if now - last_event_times.get(k, 0) >= event_cooldown
                        }
                        if not new_identities:
                            await asyncio.sleep(0)
                            continue
                        for k in new_identities:
                            last_event_times[k] = now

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

                        pre_frames = clip_buffer.get_frames()
                        post_frames_needed = int(clip_post_seconds * clip_fps)
                        post_frames: list[np.ndarray] = []

                        for _ in range(post_frames_needed):
                            if stop_event.is_set():
                                break
                            ret_p, frame_p = cap.read()
                            if not ret_p:
                                break
                            ann_p = draw_bounding_boxes(frame_p, last_detections)
                            post_frames.append(ann_p)
                            await redis_client.publish(
                                stream_channel, frame_to_bytes(ann_p)
                            )
                            await asyncio.sleep(1.0 / clip_fps)

                        all_clip_frames = pre_frames + post_frames
                        if write_clip(all_clip_frames, clip_path, fps=clip_fps):
                            clip_url = f"/clips/{clip_filename}"
                        else:
                            logger.warning(
                                "Failed to write video clip for pipeline %s", pipeline_id
                            )

                        has_face = any(
                            d.get("algorithm_code")
                            in ("insightface", "face_recognition", "face")
                            or (d.get("label") or "").startswith("face")
                            for d in last_detections
                        )
                        evt_type = (
                            "face_recognition"
                            if has_face
                            else derive_non_face_event_type(last_detections, model_type)
                        )

                        clean_dets = [
                            {k: v for k, v in d.items() if k != "embedding"}
                            for d in last_detections
                        ]

                        event_payload = {
                            "pipeline_id": pipeline_id,
                            "company_id": task.get("company_id"),
                            "camera_id": task.get("camera_id"),
                            "event_type": evt_type,
                            "payload": {
                                "detections": clean_dets,
                                "frame_number": frame_count,
                            },
                            "confidence": max(
                                (d.get("confidence", 0) for d in last_detections),
                                default=0,
                            ),
                            "snapshot_url": snapshot_url,
                            "clip_url": clip_url,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                        await redis_client.publish(
                            EVENT_CHANNEL, json.dumps(event_payload)
                        )

                    await asyncio.sleep(0)

                if cap is not None:
                    cap.release()
                    cap = None

    except asyncio.CancelledError:
        logger.info("Pipeline %s cancelled", pipeline_id)
    finally:
        if cap is not None and cap.isOpened():
            cap.release()
        for entry in loaded_models.values():
            m = entry.get("model")
            if m and hasattr(m, "unload"):
                m.unload()
        await _publish_status("PIPELINE_STOPPED")
        logger.info("Pipeline %s stopped after %d frames", pipeline_id, frame_count)
