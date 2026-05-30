import asyncio
import contextlib
import json
import logging
import os
import time
from datetime import datetime, timezone
from collections.abc import Callable
from typing import Any
from uuid import uuid4

import cv2
import numpy as np
import redis.asyncio as aioredis

from app.utils.browser_feed import parse_browser_feed_id

from worker.config import get_worker_settings
from worker.face_matcher import match_face, match_face_async
# NOTE: ``acquire_yolo`` / ``acquire_face`` / ``resolve_model_path`` are now
# called from inside the Phase 3.1 adapter modules — keep the imports light
# here so adding a new adapter doesn't have to touch this file.
from worker.models.yolo_detector import YOLODetector
from worker.utils import (
    apply_annotation_overrides,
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
from worker.inference_batcher import global_batcher
from worker.mediamtx_publisher import MediaMTXPublisher, is_publish_enabled as is_mediamtx_publish_enabled
from worker.object_tracker import (
    ObjectTracker,
    build_detection_metadata,
    compute_track_velocities,
    extrapolate_metadata_payload,
)
from worker import kafka_publisher
from worker import metrics as worker_metrics

logger = logging.getLogger(__name__)


def _bbox_overlay_enabled(ai_config: dict[str, Any]) -> bool:
    """Match API ``start_pipeline``: clean stream + metadata unless explicitly off."""
    return ai_config.get("bbox_overlay") is not False

# Phase 3.3 — per-pipeline scratch dict for custom_logic plug-ins (loitering /
# dwell_time / line_crossing). Keyed by ``pipeline_id`` so multiple pipelines
# running in the same worker don't bleed state into each other.
_CUSTOM_LOGIC_STATE: dict[str, dict[str, dict[str, Any]]] = {}

STREAM_CHANNEL_PREFIX = "ai_vision:stream:"
STREAM_META_CHANNEL_PREFIX = "ai_vision:stream_meta:"
EVENT_CHANNEL = "ai_vision:events"
BROWSER_INGEST_QUEUE_PREFIX = "ai_vision:browser_ingest:"


def _motion_small_gray(frame: np.ndarray) -> np.ndarray:
    """ลดความละเอียดสำหรับเปรียบเทียบเฟรมถัดไป (motion gate)."""
    small = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)


def _motion_gate_should_skip_cascade(
    ai_config: dict[str, Any],
    prev_gray: np.ndarray | None,
    frame: np.ndarray,
) -> tuple[bool, np.ndarray]:
    """คืน ``(skip_cascade, new_prev_gray)`` — เมื่อ ``motion_skip_inference`` และความต่างเฉลี่ยต่ำกว่า threshold."""
    gray = _motion_small_gray(frame)
    if not bool(ai_config.get("motion_skip_inference")):
        return False, gray
    try:
        thr = float(ai_config.get("motion_skip_threshold", 4.0))
    except (TypeError, ValueError):
        thr = 4.0
    if prev_gray is None:
        return False, gray
    mad = float(np.mean(cv2.absdiff(prev_gray, gray)))
    return mad < thr, gray


def _event_media_flags(ai_config: dict[str, Any]) -> tuple[bool, bool]:
    """(record_snapshot, record_clip) — default both True for legacy configs."""
    em = ai_config.get("event_media")
    if not em or not isinstance(em, dict):
        return True, True
    rs = em.get("record_snapshot", True)
    rc = em.get("record_clip", True)
    return (
        bool(rs) if isinstance(rs, bool) else True,
        bool(rc) if isinstance(rc, bool) else True,
    )


def open_video_capture(stream_url: str, protocol: str | None):
    """Open RTSP/HTTP/file-like sources; ``protocol=file`` uses a path visible in the worker
    (typically under ``CAMERA_STREAMS_DIR`` / shared ``camera_streams`` volume with the API).

    เมื่อ ``ENABLE_HW_DECODE=1`` จะลอง PyAV+NVDEC ก่อน (Phase 3 plan) แล้ว fallback
    มาที่ OpenCV เดิม. คืน object ที่มี ``isOpened()`` / ``read()`` / ``release()`` /
    ``set()`` เหมือน ``cv2.VideoCapture`` (สำหรับ HW decode จะเป็น wrapper PyAV).
    """
    from worker.hw_video_capture import open_capture
    return open_capture(stream_url, protocol)


def _sync_open_capture_prime(
    stream_url: str,
    protocol: str | None,
    prime_timeout_sec: float,
    stop_requested: Callable[[], bool],
) -> cv2.VideoCapture | None:
    """Open capture and (for RTSP/RTMP) drain buffered frames until first decode or timeout.
    Runs in a worker thread — use ``time.sleep``, not ``asyncio.sleep``."""
    cap = open_video_capture(stream_url, protocol)
    if not cap.isOpened():
        return None
    url_l = (stream_url or "").lower()
    proto_l = str(protocol or "").lower()
    if url_l.startswith(("rtsp://", "rtmp://")) or proto_l in ("rtsp", "rtmp"):
        with contextlib.suppress(Exception):
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        deadline = time.monotonic() + max(0.5, prime_timeout_sec)
        while time.monotonic() < deadline:
            if stop_requested():
                cap.release()
                return None
            ret_pr, _fr = cap.read()
            if ret_pr:
                break
            time.sleep(0.02)
    return cap


def _release_capture_safely(obj: Any) -> None:
    if obj is None or isinstance(obj, BaseException):
        return
    cap = obj
    if hasattr(cap, "isOpened") and cap.isOpened():
        with contextlib.suppress(Exception):
            cap.release()


def _load_single_model(
    model_type: str,
    model_path: str | None,
    confidence: float = 0.5,
    nms: float = 0.4,
    device: str | None = None,
) -> tuple[Any, Callable[[], None] | None]:
    """Phase 3.1 — resolve a ``model_type`` alias to its registered adapter.

    Returns the **underlying model instance** (e.g. :class:`YOLODetector` or
    :class:`FaceRecognizer`) for backwards-compat with ``inference_batcher``'s
    ``isinstance``-based dispatch; the adapter itself is created on the fly,
    loaded, and discarded — its ``release`` callback is what keeps the shared
    model cache from collecting the underlying weights too early.
    """
    from worker.adapters import get_adapter_class

    settings = get_worker_settings()
    dev = device or settings.WORKER_DEVICE
    adapter_cls = get_adapter_class(model_type)
    if adapter_cls is None:
        logger.warning("Unknown model type: %s, skipping", model_type)
        return None, None
    adapter = adapter_cls(
        model_path=model_path,
        device=dev,
        config={"confidence": confidence, "nms_threshold": nms},
    )
    try:
        adapter.load()
    except Exception:
        logger.exception("Adapter %s failed to load (model_type=%s)", adapter_cls.__name__, model_type)
        return None, None
    model = adapter.model
    # ``custom_logic`` returns the adapter itself as a truthy sentinel — the
    # cascading loop expects ``None`` here so that the step is no-op until the
    # Phase 3.3 plug-in registry handles it.
    if model_type == "custom_logic":
        return None, None
    return model, adapter.release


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
            model, release = _load_single_model(mtype, mpath, conf, nms, device=dev)
            loaded[code] = {"model": model, "config": mcfg, "_release": release}
        return loaded

    model_type = task.get("model_type", "yolov8")
    confidence = ai_config.get("confidence_threshold", settings.DEFAULT_CONFIDENCE_THRESHOLD)
    nms = ai_config.get("nms_threshold", settings.DEFAULT_NMS_THRESHOLD)
    model, release = _load_single_model(model_type, task.get("model_path"), confidence, nms, device=dev)
    return {"primary": {"model": model, "config": ai_config, "_release": release}}


def _video_capture_read(cap: cv2.VideoCapture) -> tuple[bool, Any]:
    """Sync wrapper so ``cap.read()`` can run in ``asyncio.to_thread`` (does not block other pipelines)."""
    return cap.read()


async def _run_cascading_inference(
    loaded_models: dict[str, Any],
    frame,
    frame_count: int,
    task: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Run multi-model cascading inference on a single frame using InferenceBatcher."""
    all_detections: list[dict[str, Any]] = []
    codes = list(loaded_models.keys())

    # Per-pipeline scratch dict so custom_logic plug-ins (loitering, dwell_time…)
    # can remember things across frames.
    pipeline_id = (task or {}).get("pipeline_id") or "_anon"
    custom_state_root = _CUSTOM_LOGIC_STATE.setdefault(str(pipeline_id), {})

    for idx, code in enumerate(codes):
        entry = loaded_models[code]
        model = entry["model"]
        mcfg = entry["config"]

        # Phase 3.3 — custom_logic cascade step.
        if (mcfg or {}).get("model_type") == "custom_logic":
            condition = mcfg.get("condition")
            if condition == "run_only_if_person_detected":
                if not any(d.get("label") == "person" for d in all_detections):
                    continue
            interval = mcfg.get("interval_frames")
            if interval and frame_count % interval != 0:
                continue
            try:
                from worker.custom_logic import evaluate as _eval_custom_logic
            except Exception:
                _eval_custom_logic = None  # type: ignore[assignment]
            if _eval_custom_logic is None:
                continue
            previous = all_detections
            src = mcfg.get("crop_source_algorithm_code")
            if isinstance(src, str) and src.strip():
                previous = [d for d in all_detections if d.get("algorithm_code") == src.strip()]
            new_dets = _eval_custom_logic(
                str(mcfg.get("algorithm_code") or code),
                frame=frame,
                previous_detections=previous,
                state=custom_state_root.setdefault(code, {}),
                config=mcfg,
            )
            for d in new_dets:
                d.setdefault("algorithm_code", code)
            all_detections.extend(new_dets)
            continue

        if model is None:
            continue

        condition = mcfg.get("condition")
        if condition == "run_only_if_person_detected":
            if not any(d.get("label") == "person" for d in all_detections):
                continue

        interval = mcfg.get("interval_frames")
        if interval and frame_count % interval != 0:
            continue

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
            
            bboxes = []
            for d in pool:
                lab = str(d.get("label") or "")
                if lab in labels:
                    b = d.get("bbox")
                    if isinstance(b, (list, tuple)) and len(b) == 4:
                        bboxes.append([float(x) for x in b])
                        
            padding = float(mcfg.get("crop_padding", 0.08))
            fallback = str(mcfg.get("crop_fallback", "full_frame"))
            if not bboxes:
                if fallback == "skip_step":
                    continue
                else:
                    bboxes = [None]
                    
            algo_detections = []
            for bbox in bboxes:
                work_frame = frame
                off_x, off_y = 0.0, 0.0
                if bbox is not None:
                    cropped, (off_x, off_y) = crop_frame_around_bbox(frame, bbox, padding)
                    if cropped is not None and cropped.size > 0 and cropped.shape[0] > 3 and cropped.shape[1] > 3:
                        work_frame = cropped
                    else:
                        continue
                try:
                    detections = await global_batcher.enqueue_frame(code, work_frame, model, mcfg, task or {}, frame_count)
                    offset_detection_bboxes(detections, off_x, off_y)
                    for d in detections:
                        d["algorithm_code"] = code
                    algo_detections.extend(detections)
                except Exception:
                    logger.exception("Inference error for algorithm %s", code)
                    
            all_detections.extend(algo_detections)
            continue

        try:
            detections = await global_batcher.enqueue_frame(code, frame, model, mcfg, task or {}, frame_count)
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

    def _control_status_field(control_event: str) -> str:
        if control_event == "PIPELINE_STARTED":
            return "running"
        if control_event == "PIPELINE_STOPPED":
            return "stopped"
        if control_event == "PIPELINE_ERROR":
            return "error"
        return "stopped"

    async def _publish_status(status_str: str) -> None:
        try:
            cid = task.get("company_id")
            ev = {
                "pipeline_id": pipeline_id,
                "company_id": str(cid) if cid is not None else None,
                "event_type": status_str,
                "status": _control_status_field(status_str),
                "payload": {},
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            await redis_client.publish(EVENT_CHANNEL, json.dumps(ev))
            # Phase 5: mirror to Kafka pipeline_status topic (no-op when disabled)
            await kafka_publisher.publish_pipeline_status(ev)
            worker_metrics.record_pipeline_status_change(
                from_status="running",  # best-effort — real prev is in DB
                to_status=_control_status_field(status_str),
            )
        except Exception as e:
            logger.error("Failed to publish %s event: %s", status_str, e)

    async def _fatal_pipeline_error() -> None:
        nonlocal skip_final_stop_publish
        skip_final_stop_publish = True
        try:
            from worker.pipeline_status_sync import persist_pipeline_row_status

            await persist_pipeline_row_status(pipeline_id, "error", is_active=False)
        except Exception:
            logger.exception("Failed to persist pipeline error status pipeline_id=%s", pipeline_id)
        await _publish_status("PIPELINE_ERROR")

    await _publish_status("PIPELINE_STARTED")

    load_task = asyncio.create_task(asyncio.to_thread(_load_models, task))
    loaded_models: dict[str, Any] | None = None

    target_fps = ai_config.get("target_fps", 15)
    ai_fps = ai_config.get("ai_fps", 8)  # Run AI at lower FPS to save GPU
    
    clip_pre_seconds = ai_config.get("clip_pre_seconds", 3)
    clip_post_seconds = ai_config.get("clip_post_seconds", 3)
    clip_fps = ai_config.get("clip_fps", 10)
    clip_buffer = FrameRingBuffer(max_seconds=clip_pre_seconds, fps=clip_fps)
    clip_fps_limiter = FPSLimiter(clip_fps)

    stream_fps_limiter = FPSLimiter(target_fps)
    ai_fps_limiter = FPSLimiter(ai_fps)

    event_cooldown = ai_config.get("event_cooldown_seconds", 30)
    last_event_times: dict[str, float] = {}
    rtsp_prime_timeout_sec = float(ai_config.get("rtsp_prime_timeout_sec", 8.0))

    stream_channel = f"{STREAM_CHANNEL_PREFIX}{pipeline_id}"
    frame_count = 0
    # เมื่อ fatal error — อย่า publish PIPELINE_STOPPED ใน finally (จะทับสถานะ error ใน UI/DB sync)
    skip_final_stop_publish = False

    # Smooth bbox overlay (client-rendered). When ``bbox_overlay`` is on we stream a
    # *clean* JPEG and publish metadata each stream frame (extrapolated between AI
    # inferences); the browser rAF overlay lerps toward those targets. Without
    # ``bbox_overlay`` boxes are baked into the JPEG (do not enable the client
    # overlay — that causes double boxes).
    meta_channel = f"{STREAM_META_CHANNEL_PREFIX}{pipeline_id}"
    overlay_mode = _bbox_overlay_enabled(ai_config)
    bbox_tracker = ObjectTracker() if overlay_mode else None
    last_ai_meta_payload: dict[str, Any] | None = None
    last_ai_meta_ts = 0.0
    meta_velocities: dict[int, dict[str, float]] = {}

    logger.info(
        "Pipeline %s overlay_mode=%s (ai_config.bbox_overlay=%r)",
        pipeline_id,
        overlay_mode,
        ai_config.get("bbox_overlay"),
    )

    async def _publish_detection_meta(
        dets: list[dict[str, Any]],
        frame_shape: tuple[int, ...],
    ) -> None:
        nonlocal last_ai_meta_payload, last_ai_meta_ts, meta_velocities
        if not overlay_mode or bbox_tracker is None:
            return
        try:
            h, w = int(frame_shape[0]), int(frame_shape[1])
            tracks = bbox_tracker.update(dets)
            now = time.time()
            payload = build_detection_metadata(
                tracks,
                w,
                h,
                timestamp=now,
                baked=False,
                pipeline_id=str(pipeline_id),
                model_type=str(model_type),
            )
            if last_ai_meta_payload is not None and last_ai_meta_ts > 0:
                meta_velocities = compute_track_velocities(
                    last_ai_meta_payload, last_ai_meta_ts, payload, now,
                )
            last_ai_meta_payload = payload
            last_ai_meta_ts = now
            await redis_client.publish(meta_channel, json.dumps(payload))
        except Exception:
            logger.debug("stream_meta publish failed pipeline=%s", pipeline_id, exc_info=True)

    async def _publish_stream_meta_extrapolated() -> None:
        """Advance last AI snapshot to now so overlay metadata matches stream FPS."""
        if not overlay_mode or last_ai_meta_payload is None:
            return
        try:
            now = time.time()
            payload = extrapolate_metadata_payload(
                last_ai_meta_payload, last_ai_meta_ts, now, meta_velocities,
            )
            await redis_client.publish(meta_channel, json.dumps(payload))
        except Exception:
            logger.debug(
                "stream_meta extrap publish failed pipeline=%s", pipeline_id, exc_info=True,
            )

    # MediaMTX RTSP publisher — เปิดเมื่อ ENABLE_MEDIAMTX_PUBLISH=1 (Phase 3 plan)
    # publisher จะถูก lazy-init ครั้งแรกที่ได้ขนาดเฟรมจริง (browser/RTSP ขนาดต่างกัน)
    mediamtx_publisher: MediaMTXPublisher | None = None
    mediamtx_enabled = is_mediamtx_publish_enabled()

    def _ensure_mediamtx_publisher(sample: np.ndarray) -> None:
        nonlocal mediamtx_publisher
        if not mediamtx_enabled or mediamtx_publisher is not None:
            return
        try:
            h, w = sample.shape[:2]
            mediamtx_publisher = MediaMTXPublisher(
                pipeline_id=pipeline_id, width=w, height=h, fps=float(target_fps),
            )
            if not mediamtx_publisher.start():
                mediamtx_publisher = None
        except Exception:
            logger.exception("Failed to start MediaMTX publisher (pipeline=%s)", pipeline_id)
            mediamtx_publisher = None

    async def _heartbeat_periodic() -> None:
        """Refresh Redis key even when no frames publish (browser idle, RTSP reconnect, FPS skip)."""
        hb_key = f"ai_vision:pipeline_heartbeat:{pipeline_id}"
        try:
            while not stop_event.is_set():
                try:
                    await redis_client.set(hb_key, "1", ex=90)
                except Exception:
                    logger.exception("Pipeline heartbeat Redis set failed for %s", pipeline_id)
                await asyncio.sleep(25)
        except asyncio.CancelledError:
            raise

    hb_task: asyncio.Task[None] | None = None

    reconnect_attempts = 0
    max_reconnect_attempts = 10

    cap: cv2.VideoCapture | None = None
    is_browser = (cam_proto or "").lower() == "browser"

    def _jpeg_to_frame(raw: bytes | str | memoryview) -> np.ndarray | None:
        b = raw if isinstance(raw, bytes) else bytes(raw)
        return cv2.imdecode(np.frombuffer(b, dtype=np.uint8), cv2.IMREAD_COLOR)

    async def _decode_browser_brpop(qkey: str, timeout: int = 1) -> np.ndarray | None:
        br = await redis_client.brpop(qkey, timeout=timeout)
        if br is None:
            return None
        return _jpeg_to_frame(br[1])

    async def _decode_browser_latest(qkey: str, timeout: int = 1) -> np.ndarray | None:
        """Pop the ingest queue and discard stale frames so live view stays near real-time."""
        frame = await _decode_browser_brpop(qkey, timeout=timeout)
        if frame is None:
            return None
        while True:
            raw = await redis_client.rpop(qkey)
            if raw is None:
                break
            newer = _jpeg_to_frame(raw)
            if newer is not None:
                frame = newer
        return frame

    async def _refresh_browser_frame(qkey: str, frame: np.ndarray) -> np.ndarray:
        """After slow AI, skip any backlog accumulated while inference ran."""
        while True:
            raw = await redis_client.rpop(qkey)
            if raw is None:
                break
            newer = _jpeg_to_frame(raw)
            if newer is not None:
                frame = newer
        return frame

    try:
        hb_task = asyncio.create_task(_heartbeat_periodic())
        if is_browser:
            feed_id = parse_browser_feed_id(rtsp_url)
            if not feed_id:
                load_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await load_task
                logger.error("Pipeline %s invalid browser stream_url", pipeline_id)
                await _fatal_pipeline_error()
                return
            else:
                try:
                    loaded_models = await load_task
                except Exception:
                    logger.exception(
                        "Pipeline %s failed to load models (model_path=%s)",
                        pipeline_id,
                        task.get("model_path"),
                    )
                    return
                qkey = f"{BROWSER_INGEST_QUEUE_PREFIX}{feed_id}"
                logger.info("Pipeline %s browser ingest from %s", pipeline_id, qkey)
                idle_since = time.monotonic()
                last_detections: list[dict[str, Any]] = []
                motion_prev_gray: np.ndarray | None = None
                while not stop_event.is_set():
                    frame = await _decode_browser_latest(qkey, timeout=1)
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

                    skip_motion, motion_prev_gray = _motion_gate_should_skip_cascade(
                        ai_config, motion_prev_gray, frame
                    )
                    ran_ai = False
                    if (
                        ai_fps_limiter.should_process()
                        and is_within_schedule(ai_config.get("schedule"))
                        and not skip_motion
                    ):
                        last_detections = await _run_cascading_inference(
                            loaded_models, frame, frame_count, task=task
                        )
                        last_detections = filter_detections_by_roi(
                            last_detections, frame.shape, ai_config
                        )
                        ran_ai = True
                        frame = await _refresh_browser_frame(qkey, frame)

                    dets_draw = apply_annotation_overrides(
                        last_detections, ai_config,
                    )
                    annotated = draw_bounding_boxes(frame, dets_draw)
                    stream_frame = frame.copy() if overlay_mode else annotated
                    frame_bytes = frame_to_bytes(stream_frame)

                    if clip_fps_limiter.should_process():
                        clip_buffer.push(annotated.copy())

                    await redis_client.publish(stream_channel, frame_bytes)
                    if overlay_mode and ran_ai:
                        await _publish_detection_meta(dets_draw, frame.shape)
                    elif overlay_mode:
                        await _publish_stream_meta_extrapolated()
                    if mediamtx_enabled:
                        _ensure_mediamtx_publisher(annotated)
                        if mediamtx_publisher is not None:
                            mediamtx_publisher.write_frame(annotated)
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

                        record_snapshot, record_clip = _event_media_flags(ai_config)
                        snapshot_url = None
                        clip_url = None

                        if record_snapshot:
                            snapshots_dir = os.environ.get("SNAPSHOTS_DIR", "/app/snapshots")
                            os.makedirs(snapshots_dir, exist_ok=True)
                            snap_filename = f"{pipeline_id}_{uuid4().hex[:8]}.jpg"
                            snap_path = os.path.join(snapshots_dir, snap_filename)
                            cv2.imwrite(snap_path, annotated)
                            snapshot_url = f"/snapshots/{snap_filename}"
                            try:
                                from app.utils.snapshot_thumbnails import write_snapshot_thumbnail

                                write_snapshot_thumbnail(snap_path)
                            except Exception:
                                pass

                        if record_clip:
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
                                ann_p = draw_bounding_boxes(frame_p, dets_draw)
                                post_frames.append(ann_p)
                                stream_p = frame_p.copy() if overlay_mode else ann_p
                                await redis_client.publish(
                                    stream_channel, frame_to_bytes(stream_p)
                                )
                                await asyncio.sleep(1.0 / clip_fps)

                            all_clip_frames = pre_frames + post_frames
                            if write_clip(all_clip_frames, clip_path, fps=clip_fps):
                                clip_url = f"/clips/{clip_filename}"
                            else:
                                logger.warning(
                                    "Failed to write video clip for pipeline %s (frames=%d path=%s)",
                                    pipeline_id,
                                    len(all_clip_frames),
                                    clip_path,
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
                            {
                                k: v
                                for k, v in d.items()
                                if k not in ("embedding", "_override_bgr")
                            }
                            for d in last_detections
                        ]

                        event_payload = {
                            "ingest_id": str(uuid4()),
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
                        # Phase 5: mirror to Kafka events topic — when ENABLE_KAFKA_BROKER=1
                        await kafka_publisher.publish_event(event_payload)
                        worker_metrics.record_event_published(evt_type, pipeline_id)

                    await asyncio.sleep(0)
        else:
            while not stop_event.is_set():
                cap_result, lm_result = await asyncio.gather(
                    asyncio.to_thread(
                        _sync_open_capture_prime,
                        rtsp_url,
                        task.get("camera_protocol"),
                        rtsp_prime_timeout_sec,
                        stop_event.is_set,
                    ),
                    load_task,
                    return_exceptions=True,
                )

                if isinstance(lm_result, BaseException):
                    _release_capture_safely(cap_result)
                    logger.exception(
                        "Pipeline %s failed to load models (model_path=%s)",
                        pipeline_id,
                        task.get("model_path"),
                        exc_info=lm_result,
                    )
                    await _fatal_pipeline_error()
                    return

                loaded_models = lm_result

                cap: cv2.VideoCapture | None = None
                if isinstance(cap_result, BaseException):
                    logger.exception(
                        "Pipeline %s error while opening stream",
                        pipeline_id,
                        exc_info=cap_result,
                    )
                elif cap_result is not None and cap_result.isOpened():
                    cap = cap_result
                else:
                    if cap_result is not None:
                        _release_capture_safely(cap_result)
                    logger.error("Failed to open video stream: %s", rtsp_url)

                if cap is None:
                    reconnect_attempts += 1
                    worker_metrics.pipeline_reconnects.labels(pipeline_id=pipeline_id).inc()
                    if reconnect_attempts >= max_reconnect_attempts:
                        logger.error(
                            "Max reconnect attempts reached for pipeline %s, stopping",
                            pipeline_id,
                        )
                        await _fatal_pipeline_error()
                        return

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
                motion_prev_gray_rt: np.ndarray | None = None

                while not stop_event.is_set():
                    ret, frame = await asyncio.to_thread(_video_capture_read, cap)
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

                    skip_motion, motion_prev_gray_rt = _motion_gate_should_skip_cascade(
                        ai_config, motion_prev_gray_rt, frame
                    )
                    ran_ai = False
                    if (
                        ai_fps_limiter.should_process()
                        and is_within_schedule(ai_config.get("schedule"))
                        and not skip_motion
                    ):
                        last_detections = await _run_cascading_inference(
                            loaded_models, frame, frame_count, task=task
                        )
                        last_detections = filter_detections_by_roi(
                            last_detections, frame.shape, ai_config
                        )
                        ran_ai = True

                    dets_draw = apply_annotation_overrides(
                        last_detections, ai_config,
                    )
                    annotated = draw_bounding_boxes(frame, dets_draw)
                    stream_frame = frame.copy() if overlay_mode else annotated
                    frame_bytes = frame_to_bytes(stream_frame)

                    if clip_fps_limiter.should_process():
                        clip_buffer.push(annotated.copy())

                    await redis_client.publish(stream_channel, frame_bytes)
                    if overlay_mode and ran_ai:
                        await _publish_detection_meta(dets_draw, frame.shape)
                    elif overlay_mode:
                        await _publish_stream_meta_extrapolated()
                    if mediamtx_enabled:
                        _ensure_mediamtx_publisher(annotated)
                        if mediamtx_publisher is not None:
                            mediamtx_publisher.write_frame(annotated)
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

                        record_snapshot, record_clip = _event_media_flags(ai_config)
                        snapshot_url = None
                        clip_url = None

                        if record_snapshot:
                            snapshots_dir = os.environ.get("SNAPSHOTS_DIR", "/app/snapshots")
                            os.makedirs(snapshots_dir, exist_ok=True)
                            snap_filename = f"{pipeline_id}_{uuid4().hex[:8]}.jpg"
                            snap_path = os.path.join(snapshots_dir, snap_filename)
                            cv2.imwrite(snap_path, annotated)
                            snapshot_url = f"/snapshots/{snap_filename}"
                            try:
                                from app.utils.snapshot_thumbnails import write_snapshot_thumbnail

                                write_snapshot_thumbnail(snap_path)
                            except Exception:
                                pass

                        if record_clip:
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
                                ret_p, frame_p = await asyncio.to_thread(_video_capture_read, cap)
                                if not ret_p:
                                    break
                                ann_p = draw_bounding_boxes(frame_p, dets_draw)
                                post_frames.append(ann_p)
                                stream_p = frame_p.copy() if overlay_mode else ann_p
                                await redis_client.publish(
                                    stream_channel, frame_to_bytes(stream_p)
                                )
                                await asyncio.sleep(1.0 / clip_fps)

                            all_clip_frames = pre_frames + post_frames
                            if write_clip(all_clip_frames, clip_path, fps=clip_fps):
                                clip_url = f"/clips/{clip_filename}"
                            else:
                                logger.warning(
                                    "Failed to write video clip for pipeline %s (frames=%d path=%s)",
                                    pipeline_id,
                                    len(all_clip_frames),
                                    clip_path,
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
                            {
                                k: v
                                for k, v in d.items()
                                if k not in ("embedding", "_override_bgr")
                            }
                            for d in last_detections
                        ]

                        event_payload = {
                            "ingest_id": str(uuid4()),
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
                        # Phase 5: mirror to Kafka events topic — when ENABLE_KAFKA_BROKER=1
                        await kafka_publisher.publish_event(event_payload)
                        worker_metrics.record_event_published(evt_type, pipeline_id)

                    await asyncio.sleep(0)

                if cap is not None:
                    cap.release()
                    cap = None

    except asyncio.CancelledError:
        logger.info("Pipeline %s cancelled", pipeline_id)
    finally:
        if hb_task is not None:
            hb_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await hb_task
        if cap is not None and cap.isOpened():
            cap.release()
        if mediamtx_publisher is not None:
            try:
                mediamtx_publisher.stop()
            except Exception:
                logger.exception("MediaMTX publisher cleanup failed (pipeline=%s)", pipeline_id)
        if loaded_models is not None:
            for entry in loaded_models.values():
                rel = entry.get("_release")
                if rel is not None:
                    rel()
                else:
                    m = entry.get("model")
                    if m and hasattr(m, "unload"):
                        m.unload()
        if not skip_final_stop_publish:
            await _publish_status("PIPELINE_STOPPED")
        logger.info("Pipeline %s stopped after %d frames", pipeline_id, frame_count)
