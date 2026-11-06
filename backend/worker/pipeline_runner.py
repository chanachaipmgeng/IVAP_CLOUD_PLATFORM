import asyncio
import contextlib
import json
import logging
import os
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import cv2
import numpy as np
import redis.asyncio as aioredis

from app.utils.browser_feed import parse_browser_feed_id
from worker import kafka_publisher
from worker import metrics as worker_metrics
from worker.config import get_worker_settings
from worker.face_matcher import match_face_async
from worker.inference_batcher import global_batcher
from worker.mediamtx_publisher import MediaMTXPublisher
from worker.mediamtx_publisher import is_publish_enabled as is_mediamtx_publish_enabled

# NOTE: ``acquire_yolo`` / ``acquire_face`` / ``resolve_model_path`` are now
# called from inside the Phase 3.1 adapter modules — keep the imports light
# here so adding a new adapter doesn't have to touch this file.
from worker.object_tracker import (
    ObjectTracker,
    build_detection_metadata,
)
from worker.utils import (
    FPSLimiter,
    FrameRingBuffer,
    apply_annotation_overrides,
    crop_frame_around_bbox,
    derive_non_face_event_type,
    detections_triggering_event,
    draw_bounding_boxes,
    filter_detections_by_labels,
    filter_detections_by_roi,
    frame_to_bytes,
    is_within_schedule,
    offset_detection_bboxes,
    should_trigger_event,
    write_clip,
)

logger = logging.getLogger(__name__)


def _bbox_overlay_enabled(ai_config: dict[str, Any]) -> bool:
    """Match API ``start_pipeline``: clean stream + metadata unless explicitly off."""
    return ai_config.get("bbox_overlay") is not False


def _stream_jpeg_quality(ai_config: dict[str, Any]) -> int:
    """JPEG quality for live WebSocket stream (lower = smaller/faster decode)."""
    raw = ai_config.get("stream_jpeg_quality", 72)
    try:
        q = int(raw)
    except (TypeError, ValueError):
        return 72
    return max(50, min(95, q))


# Phase 3.3 — per-pipeline scratch dict for custom_logic plug-ins (loitering /
# dwell_time / line_crossing). Keyed by ``pipeline_id`` so multiple pipelines
# running in the same worker don't bleed state into each other.
_CUSTOM_LOGIC_STATE: dict[str, dict[str, dict[str, Any]]] = {}

STREAM_CHANNEL_PREFIX = "ai_vision:stream:"
STREAM_META_CHANNEL_PREFIX = "ai_vision:stream_meta:"
EVENT_CHANNEL = "ai_vision:events"
EVENTS_STREAM_KEY = "ai_vision:events_stream"
EVENT_COOLDOWN_KEY_PREFIX = "ai_vision:event_cooldown:"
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
        logger.exception(
            "Adapter %s failed to load (model_type=%s)",
            adapter_cls.__name__,
            model_type,
        )
        return None, None
    model = adapter.model
    # ``custom_logic`` returns the adapter itself as a truthy sentinel — the
    # cascading loop expects ``None`` here so that the step is no-op until the
    # Phase 3.3 plug-in registry handles it.
    if model_type == "custom_logic":
        return None, None
    return model, adapter.release


def _expand_cascade_models_config(
    ai_config: dict[str, Any],
    task: dict[str, Any],
) -> list[dict[str, Any]] | None:
    """Legacy preset rows only set ``cascade.models`` — expand for the worker loop."""
    models_config = ai_config.get("models")
    if isinstance(models_config, list) and models_config:
        return models_config

    cascade = ai_config.get("cascade") or {}
    if not cascade.get("enabled"):
        return None
    raw = cascade.get("models")
    if not isinstance(raw, list) or not raw:
        return None

    expanded: list[dict[str, Any]] = []
    for row in raw:
        if not isinstance(row, dict):
            continue
        role = row.get("role")
        fpath = row.get("file_path") or task.get("model_path")
        if role == "person_detection":
            expanded.append(
                {
                    "algorithm_code": "person_detection",
                    "model_type": "yolov8",
                    "model_path": fpath,
                    "confidence": 0.45,
                    "detection_labels": ["person"],
                }
            )
        elif role == "attribute_detection":
            expanded.append(
                {
                    "algorithm_code": "safety_helmet",
                    "model_type": "yolov8",
                    "model_path": fpath,
                    "confidence": 0.35,
                    "condition": "run_only_if_person_detected",
                    "crop_from_previous": True,
                    "crop_target_labels": ["person"],
                    "crop_padding": 0.12,
                }
            )
    return expanded or None


def _load_models(task: dict[str, Any]) -> dict[str, Any]:
    """Load single or multiple models based on ai_config.models[] array."""
    settings = get_worker_settings()
    ai_config = task.get("ai_config") or {}
    models_config = _expand_cascade_models_config(ai_config, task)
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
    confidence = ai_config.get(
        "confidence_threshold", settings.DEFAULT_CONFIDENCE_THRESHOLD
    )
    nms = ai_config.get("nms_threshold", settings.DEFAULT_NMS_THRESHOLD)
    model, release = _load_single_model(
        model_type, task.get("model_path"), confidence, nms, device=dev
    )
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
                previous = [
                    d for d in all_detections if d.get("algorithm_code") == src.strip()
                ]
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
                pool = [
                    d for d in all_detections if d.get("algorithm_code") == src.strip()
                ]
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
                    cropped, (off_x, off_y) = crop_frame_around_bbox(
                        frame, bbox, padding
                    )
                    if (
                        cropped is not None
                        and cropped.size > 0
                        and cropped.shape[0] > 3
                        and cropped.shape[1] > 3
                    ):
                        work_frame = cropped
                    else:
                        continue
                try:
                    detections = await global_batcher.enqueue_frame(
                        code, work_frame, model, mcfg, task or {}, frame_count
                    )
                    offset_detection_bboxes(detections, off_x, off_y)
                    for d in detections:
                        d["algorithm_code"] = code
                    algo_detections.extend(
                        filter_detections_by_labels(
                            detections, mcfg.get("detection_labels")
                        )
                    )
                except Exception:
                    logger.exception("Inference error for algorithm %s", code)

            all_detections.extend(algo_detections)
            continue

        try:
            detections = await global_batcher.enqueue_frame(
                code, frame, model, mcfg, task or {}, frame_count
            )
            for d in detections:
                d["algorithm_code"] = code
            all_detections.extend(
                filter_detections_by_labels(detections, mcfg.get("detection_labels"))
            )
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
                    det["embedding"],
                    company_id,
                    settings.DATABASE_URL,
                    threshold=face_threshold,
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
        pipeline_id,
        rtsp_url,
        cam_proto,
        model_type,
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
                "timestamp": datetime.now(UTC).isoformat(),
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

    async def _fatal_pipeline_error(message: str | None = None) -> None:
        nonlocal skip_final_stop_publish
        skip_final_stop_publish = True
        try:
            from worker.main import WORKER_ID
            from worker.pipeline_status_sync import persist_pipeline_row_status

            await persist_pipeline_row_status(
                pipeline_id,
                "error",
                is_active=False,
                error_message=message,
                worker_id=WORKER_ID,
            )
        except Exception:
            logger.exception(
                "Failed to persist pipeline error status pipeline_id=%s", pipeline_id
            )
        await _publish_status("PIPELINE_ERROR")

    running_confirmed = False

    async def _confirm_running_once() -> None:
        """Flip DB ``starting`` → ``running`` after the first decoded frame."""
        nonlocal running_confirmed
        if running_confirmed:
            return
        running_confirmed = True
        try:
            from worker.main import WORKER_ID
            from worker.pipeline_status_sync import persist_pipeline_row_status

            await persist_pipeline_row_status(
                pipeline_id,
                "running",
                is_active=True,
                worker_id=WORKER_ID,
            )
        except Exception:
            logger.exception(
                "Failed to persist pipeline running status pipeline_id=%s", pipeline_id
            )
        await _publish_status("PIPELINE_STARTED")

    # API already set DB status to ``starting``; wait for first frame before
    # publishing PIPELINE_STARTED / confirming ``running``.

    load_task = asyncio.create_task(asyncio.to_thread(_load_models, task))
    loaded_models: dict[str, Any] | None = None

    target_fps = ai_config.get("target_fps", 12)
    ai_fps = ai_config.get("ai_fps", 6)  # Run AI at lower FPS to save GPU
    stream_jpeg_q = _stream_jpeg_quality(ai_config)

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
    ai_pass_count = 0
    # เมื่อ fatal error — อย่า publish PIPELINE_STOPPED ใน finally (จะทับสถานะ error ใน UI/DB sync)
    skip_final_stop_publish = False

    # Smooth bbox overlay (client-rendered). When ``bbox_overlay`` is on we stream a
    # *clean* JPEG and publish metadata on AI frames only; the browser rAF overlay
    # interpolates between snapshots. Without ``bbox_overlay`` boxes are baked into
    # the JPEG (do not enable the client overlay — that causes double boxes).
    meta_channel = f"{STREAM_META_CHANNEL_PREFIX}{pipeline_id}"
    overlay_mode = _bbox_overlay_enabled(ai_config)
    bbox_tracker = ObjectTracker(smoothing=0.35) if overlay_mode else None

    logger.info(
        "Pipeline %s overlay_mode=%s (ai_config.bbox_overlay=%r)",
        pipeline_id,
        overlay_mode,
        ai_config.get("bbox_overlay"),
    )

    # ── Idle-stream gating ──
    # The live WebSocket view is the only consumer of ``stream_channel``; when no
    # one is watching there are zero pub/sub subscribers. Encoding + publishing a
    # JPEG every frame for nobody wastes CPU across every idle pipeline, so gate
    # the stream on a *cached* subscriber count (a per-frame PUBSUB round-trip
    # would defeat the purpose). AI, events and clip recording are unaffected.
    stream_idle_skip = ai_config.get("stream_idle_skip", True) is not False
    try:
        viewer_check_interval = float(
            ai_config.get("stream_viewer_check_interval_sec", 1.0)
        )
    except (TypeError, ValueError):
        viewer_check_interval = 1.0
    _viewer_cache: dict[str, dict[str, Any]] = {}

    async def _channel_has_subscribers(channel: str) -> bool:
        """Cached ``PUBSUB NUMSUB`` per channel — skip producing for a channel
        nobody listens to, without a per-frame Redis round-trip. Fails open."""
        if not stream_idle_skip:
            return True
        now = time.monotonic()
        st = _viewer_cache.setdefault(channel, {"ts": 0.0, "on": True})
        if now - st["ts"] >= viewer_check_interval:
            st["ts"] = now
            try:
                subs = await redis_client.pubsub_numsub(channel)
                st["on"] = bool(subs) and int(subs[0][1]) > 0
            except Exception:
                st["on"] = True  # never let a Redis hiccup blank a live view
        return bool(st["on"])

    async def _stream_has_viewers() -> bool:
        return await _channel_has_subscribers(stream_channel)

    detection_state: dict[str, list[dict[str, Any]]] = {"last": []}

    async def _cancel_ai_task(ai_task: asyncio.Task[None] | None) -> None:
        if ai_task is None or ai_task.done():
            return
        ai_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await ai_task

    async def _emit_detection_event_if_needed(
        last_dets: list[dict[str, Any]],
        annotated: np.ndarray,
        dets_draw: list[dict[str, Any]],
        fc: int,
        *,
        browser_qkey: str | None = None,
        rtsp_cap: cv2.VideoCapture | None = None,
    ) -> None:
        if not should_trigger_event(last_dets, ai_config):
            return
        now = time.monotonic()
        identity_keys: set[str] = set()
        for d in last_dets:
            label = str(d.get("label") or "event").strip() or "event"
            if label.startswith("face"):
                identity_keys.add(f"face:{d.get('matched_user_id') or 'unknown'}")
            else:
                # Per-label cooldown — PPE classes must not suppress each other.
                identity_keys.add(f"label:{label}")
        if not identity_keys:
            identity_keys.add("label:_general")

        new_identities: set[str] = set()
        cooldown_ttl = max(1, int(event_cooldown))
        for k in identity_keys:
            # Prefer Redis so cooldown survives worker restart; fall back to memory.
            redis_ok = False
            try:
                rkey = f"{EVENT_COOLDOWN_KEY_PREFIX}{pipeline_id}:{k}"
                was_set = await redis_client.set(rkey, "1", nx=True, ex=cooldown_ttl)
                redis_ok = True
                if was_set:
                    new_identities.add(k)
            except Exception:
                logger.debug(
                    "event cooldown redis failed pipeline=%s",
                    pipeline_id,
                    exc_info=True,
                )
            if not redis_ok and now - last_event_times.get(k, 0) >= event_cooldown:
                new_identities.add(k)
        if not new_identities:
            return
        for k in new_identities:
            last_event_times[k] = now

        record_snapshot, record_clip = _event_media_flags(ai_config)
        snapshot_url = None
        clip_url = None

        if record_snapshot:
            snapshots_dir = os.environ.get("SNAPSHOTS_DIR", "/app/snapshots")
            snap_filename = f"{pipeline_id}_{uuid4().hex[:8]}.jpg"
            snap_path = os.path.join(snapshots_dir, snap_filename)

            def _persist_snapshot(path: str, img: np.ndarray) -> None:
                # imencode + disk write + thumbnail are blocking I/O+CPU; keep them
                # off the event loop so a detection doesn't stall other pipelines.
                os.makedirs(os.path.dirname(path), exist_ok=True)
                cv2.imwrite(path, img)
                try:
                    from app.utils.snapshot_thumbnails import write_snapshot_thumbnail

                    write_snapshot_thumbnail(path)
                except Exception:
                    pass

            await asyncio.to_thread(_persist_snapshot, snap_path, annotated)
            snapshot_url = f"/snapshots/{snap_filename}"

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
                if browser_qkey is not None:
                    frame_p = await _decode_browser_brpop(browser_qkey, timeout=2)
                    if frame_p is None:
                        break
                elif rtsp_cap is not None:
                    ret_p, frame_p = await asyncio.to_thread(
                        _video_capture_read, rtsp_cap
                    )
                    if not ret_p:
                        break
                else:
                    break
                ann_p = await asyncio.to_thread(draw_bounding_boxes, frame_p, dets_draw)
                post_frames.append(ann_p)
                if await _stream_has_viewers():
                    stream_p = frame_p.copy() if overlay_mode else ann_p
                    await redis_client.publish(
                        stream_channel,
                        await asyncio.to_thread(
                            frame_to_bytes, stream_p, stream_jpeg_q
                        ),
                    )
                await asyncio.sleep(1.0 / clip_fps)

            all_clip_frames = pre_frames + post_frames
            # write_clip is sync OpenCV/ffmpeg — never block the event loop.
            clip_ok = await asyncio.to_thread(
                write_clip, all_clip_frames, clip_path, clip_fps
            )
            if clip_ok:
                clip_url = f"/clips/{clip_filename}"
            else:
                logger.warning(
                    "Failed to write video clip for pipeline %s (frames=%d path=%s)",
                    pipeline_id,
                    len(all_clip_frames),
                    clip_path,
                )

        has_face = any(
            d.get("algorithm_code") in ("insightface", "face_recognition", "face")
            or (d.get("label") or "").startswith("face")
            for d in last_dets
        )
        triggering = detections_triggering_event(last_dets, ai_config)
        evt_type = (
            "face_recognition"
            if has_face
            else derive_non_face_event_type(triggering or last_dets, model_type)
        )

        clean_dets = [
            {k: v for k, v in d.items() if k not in ("embedding", "_override_bgr")}
            for d in last_dets
        ]

        event_payload = {
            "ingest_id": str(uuid4()),
            "pipeline_id": pipeline_id,
            "company_id": task.get("company_id"),
            "camera_id": task.get("camera_id"),
            "event_type": evt_type,
            "payload": {
                "detections": clean_dets,
                "frame_number": fc,
            },
            "confidence": max(
                (d.get("confidence", 0) for d in last_dets),
                default=0,
            ),
            "snapshot_url": snapshot_url,
            "clip_url": clip_url,
            "timestamp": datetime.now(UTC).isoformat(),
        }
        payload_json = json.dumps(event_payload)
        # Durable ingest for the API consumer (at-least-once via consumer group).
        try:
            await redis_client.xadd(
                EVENTS_STREAM_KEY,
                {"payload": payload_json},
                maxlen=10_000,
                approximate=True,
            )
        except Exception:
            logger.exception(
                "Failed to XADD event to stream pipeline=%s — falling back to pubsub only",
                pipeline_id,
            )
        # Live fanout for /ws/events clients (at-most-once, unchanged).
        await redis_client.publish(EVENT_CHANNEL, payload_json)
        await kafka_publisher.publish_event(event_payload)
        worker_metrics.record_event_published(evt_type, pipeline_id)

    async def _run_ai_pass(
        frame_ai: np.ndarray,
        fc: int,
        *,
        browser_qkey: str | None = None,
        rtsp_cap: cv2.VideoCapture | None = None,
    ) -> None:
        try:
            dets = await _run_cascading_inference(
                loaded_models, frame_ai, fc, task=task
            )
            dets = filter_detections_by_roi(dets, frame_ai.shape, ai_config)
            detection_state["last"] = dets
            dets_draw = apply_annotation_overrides(dets, ai_config)
            if overlay_mode:
                await _publish_detection_meta(dets_draw, frame_ai.shape)
            annotated = await asyncio.to_thread(
                draw_bounding_boxes, frame_ai, dets_draw
            )
            await _emit_detection_event_if_needed(
                dets,
                annotated,
                dets_draw,
                fc,
                browser_qkey=browser_qkey,
                rtsp_cap=rtsp_cap,
            )
        except Exception:
            logger.exception("AI inference pass failed pipeline=%s", pipeline_id)

    async def _publish_detection_meta(
        dets: list[dict[str, Any]],
        frame_shape: tuple[int, ...],
    ) -> None:
        if not overlay_mode or bbox_tracker is None:
            return
        # Overlay metadata reaches the browser via /ws/detections AND /ws/stream,
        # both of which subscribe to the meta channel. Gate on THAT channel — not
        # the video stream channel — so the overlay still works in WebRTC mode
        # (those viewers watch via MediaMTX and never sub to the stream channel).
        if not await _channel_has_subscribers(meta_channel):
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
                ai_snapshot=True,
            )
            await redis_client.publish(meta_channel, json.dumps(payload))
        except Exception:
            logger.debug(
                "stream_meta publish failed pipeline=%s", pipeline_id, exc_info=True
            )

    # MediaMTX RTSP publisher — เปิดเมื่อ ENABLE_MEDIAMTX_PUBLISH=1 (Phase 3 plan)
    # publisher จะถูก lazy-init ครั้งแรกที่ได้ขนาดเฟรมจริง (browser/RTSP ขนาดต่างกัน)
    mediamtx_publisher: MediaMTXPublisher | None = None
    mediamtx_enabled = is_mediamtx_publish_enabled()
    _mediamtx_last_attempt = 0.0

    def _ensure_mediamtx_publisher(sample: np.ndarray) -> None:
        nonlocal mediamtx_publisher, _mediamtx_last_attempt
        if not mediamtx_enabled:
            return
        # Healthy — nothing to do.
        if mediamtx_publisher is not None and mediamtx_publisher.is_running:
            return
        # Not yet created, OR died (MediaMTX times out an idle RTSP publish when the
        # camera briefly starves → ffmpeg broken pipe → write_frame stops it). The
        # WebRTC view then stays black forever. (Re)create it — throttled so a truly
        # down MediaMTX doesn't respawn ffmpeg every frame; recovers ~3s after frames
        # resume.
        now = time.monotonic()
        if now - _mediamtx_last_attempt < 3.0:
            return
        _mediamtx_last_attempt = now
        if mediamtx_publisher is not None:
            try:
                mediamtx_publisher.stop()
            except Exception:
                pass
            mediamtx_publisher = None
        try:
            h, w = sample.shape[:2]
            pub = MediaMTXPublisher(
                pipeline_id=pipeline_id,
                width=w,
                height=h,
                fps=float(target_fps),
            )
            if pub.start():
                mediamtx_publisher = pub
                logger.info("MediaMTX publisher (re)started pipeline=%s", pipeline_id)
        except Exception:
            logger.exception(
                "Failed to start MediaMTX publisher (pipeline=%s)", pipeline_id
            )
            mediamtx_publisher = None

    async def _heartbeat_periodic() -> None:
        """Refresh Redis key even when no frames publish (browser idle, RTSP reconnect, FPS skip).

        Also flushes per-pipeline metrics (rolling FPS gauge + frame counters)
        from the loop-local counters so the hot frame loop stays metric-free."""
        hb_key = f"ai_vision:pipeline_heartbeat:{pipeline_id}"
        last_frames = 0
        last_ai = 0
        last_t = time.monotonic()
        try:
            while not stop_event.is_set():
                try:
                    await redis_client.set(hb_key, "1", ex=90)
                except Exception:
                    logger.exception(
                        "Pipeline heartbeat Redis set failed for %s", pipeline_id
                    )
                try:
                    now_t = time.monotonic()
                    dt = now_t - last_t
                    frame_delta = frame_count - last_frames
                    ai_delta = ai_pass_count - last_ai
                    if dt > 0:
                        worker_metrics.pipeline_fps.labels(pipeline_id=pipeline_id).set(
                            frame_delta / dt
                        )
                    if frame_delta > 0:
                        worker_metrics.pipeline_frames_total.labels(
                            pipeline_id=pipeline_id, stage="read"
                        ).inc(frame_delta)
                    if ai_delta > 0:
                        worker_metrics.pipeline_frames_total.labels(
                            pipeline_id=pipeline_id, stage="ai"
                        ).inc(ai_delta)
                    last_frames, last_ai, last_t = frame_count, ai_pass_count, now_t
                except Exception:
                    logger.exception(
                        "Pipeline metrics flush failed for %s", pipeline_id
                    )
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
        # imdecode is CPU-bound — keep it off the event loop.
        return await asyncio.to_thread(_jpeg_to_frame, br[1])

    async def _decode_browser_latest(qkey: str, timeout: int = 1) -> np.ndarray | None:
        """Pop the ingest queue and discard stale frames so live view stays near real-time."""
        frame = await _decode_browser_brpop(qkey, timeout=timeout)
        if frame is None:
            return None
        while True:
            raw = await redis_client.rpop(qkey)
            if raw is None:
                break
            newer = await asyncio.to_thread(_jpeg_to_frame, raw)
            if newer is not None:
                frame = newer
        return frame

    _feed_status: str | None = None

    async def _publish_feed_status(status: str) -> None:
        """Tell live clients when a browser pipeline is idle waiting for getUserMedia frames."""
        nonlocal _feed_status
        if _feed_status == status:
            return
        _feed_status = status
        payload = {
            "pipeline_id": str(pipeline_id),
            "feed_status": status,
            "timestamp": datetime.now(UTC).isoformat(),
        }
        try:
            await redis_client.publish(meta_channel, json.dumps(payload))
        except Exception:
            logger.debug(
                "feed_status meta publish failed pipeline=%s",
                pipeline_id,
                exc_info=True,
            )
        try:
            # Keep in sync with RedisService.PIPELINE_STATUS_CHANNEL / /ws/pipeline-status.
            status_channel = "ai_vision:pipeline_status_updates"
            ev = {
                "pipeline_id": str(pipeline_id),
                "company_id": str(task.get("company_id"))
                if task.get("company_id")
                else None,
                "event_type": "PIPELINE_FEED_STATUS",
                "status": "running" if status == "live" else status,
                "payload": {"feed_status": status},
                "timestamp": payload["timestamp"],
            }
            await redis_client.publish(status_channel, json.dumps(ev))
        except Exception:
            logger.debug(
                "feed_status status publish failed pipeline=%s",
                pipeline_id,
                exc_info=True,
            )

    try:
        hb_task = asyncio.create_task(_heartbeat_periodic())
        if is_browser:
            feed_id = parse_browser_feed_id(rtsp_url)
            if not feed_id:
                load_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await load_task
                logger.error("Pipeline %s invalid browser stream_url", pipeline_id)
                await _fatal_pipeline_error("Invalid browser stream_url")
                return
            else:
                # Stream browser frames immediately; enable AI once models finish
                # loading (warmup usually makes this near-instant, but cold starts
                # and InsightFace CUDA priming must not block live video).
                qkey = f"{BROWSER_INGEST_QUEUE_PREFIX}{feed_id}"
                logger.info(
                    "Pipeline %s browser ingest from %s (AI waits for models)",
                    pipeline_id,
                    qkey,
                )
                idle_since = time.monotonic()
                detection_state["last"] = []
                motion_prev_gray: np.ndarray | None = None
                ai_task: asyncio.Task[None] | None = None
                models_ready_logged = False
                while not stop_event.is_set():
                    if loaded_models is None and load_task.done():
                        try:
                            loaded_models = load_task.result()
                        except Exception:
                            logger.exception(
                                "Pipeline %s failed to load models (model_path=%s)",
                                pipeline_id,
                                task.get("model_path"),
                            )
                            await _fatal_pipeline_error(
                                f"Failed to load models (model_path={task.get('model_path')})"
                            )
                            return
                        if not models_ready_logged:
                            logger.info(
                                "Pipeline %s models ready — AI enabled", pipeline_id
                            )
                            models_ready_logged = True

                    if not stream_fps_limiter.should_process():
                        await asyncio.sleep(0.002)
                        continue

                    frame = await _decode_browser_latest(qkey, timeout=1)
                    if frame is None:
                        if time.monotonic() - idle_since > 30:
                            logger.warning(
                                "No browser frames for 30s pipeline %s", pipeline_id
                            )
                            await _publish_feed_status("waiting_for_feed")
                            idle_since = time.monotonic()
                        continue
                    idle_since = time.monotonic()
                    await _confirm_running_once()
                    await _publish_feed_status("live")

                    skip_motion, motion_prev_gray = _motion_gate_should_skip_cascade(
                        ai_config, motion_prev_gray, frame
                    )

                    dets_draw = apply_annotation_overrides(
                        detection_state["last"],
                        ai_config,
                    )
                    do_clip_push = clip_fps_limiter.should_process()
                    stream_on = await _stream_has_viewers()
                    # A display frame is needed for the WS stream (only when watched)
                    # OR the MediaMTX/WebRTC publisher (whenever enabled — its viewers
                    # watch via WHEP and don't subscribe to the stream channel).
                    need_stream_frame = stream_on or mediamtx_enabled
                    # draw_bounding_boxes is heavy (PIL text + full-frame color
                    # convert). Only draw when a frame needs it: the clip buffer this
                    # tick, or a baked (non-overlay) display frame.
                    need_draw = do_clip_push or (need_stream_frame and not overlay_mode)
                    annotated = (
                        await asyncio.to_thread(draw_bounding_boxes, frame, dets_draw)
                        if need_draw
                        else None
                    )

                    if do_clip_push and annotated is not None:
                        clip_buffer.push(annotated.copy())

                    stream_frame = None
                    if need_stream_frame:
                        stream_frame = frame.copy() if overlay_mode else annotated

                    if stream_on and stream_frame is not None:
                        # imencode is CPU-bound but releases the GIL — run it off
                        # the event loop so concurrent pipelines encode in parallel
                        # instead of serializing on the single loop thread.
                        frame_bytes = await asyncio.to_thread(
                            frame_to_bytes, stream_frame, stream_jpeg_q
                        )
                        await redis_client.publish(stream_channel, frame_bytes)

                    if (
                        loaded_models is not None
                        and ai_fps_limiter.should_process()
                        and is_within_schedule(ai_config.get("schedule"))
                        and not skip_motion
                    ):
                        if ai_task is None or ai_task.done():
                            if ai_task is not None:
                                with contextlib.suppress(Exception):
                                    ai_task.result()
                            ai_task = asyncio.create_task(
                                _run_ai_pass(
                                    frame.copy(),
                                    frame_count,
                                    browser_qkey=qkey,
                                )
                            )
                            ai_pass_count += 1
                    if mediamtx_enabled and stream_frame is not None:
                        _ensure_mediamtx_publisher(stream_frame)
                        if mediamtx_publisher is not None:
                            mediamtx_publisher.write_frame(stream_frame)
                    frame_count += 1

                    await asyncio.sleep(0)
                await _cancel_ai_task(ai_task)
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
                    await _fatal_pipeline_error(
                        f"Failed to load models (model_path={task.get('model_path')})"
                    )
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
                    worker_metrics.pipeline_reconnects.labels(
                        pipeline_id=pipeline_id
                    ).inc()
                    if reconnect_attempts >= max_reconnect_attempts:
                        logger.error(
                            "Max reconnect attempts reached for pipeline %s, stopping",
                            pipeline_id,
                        )
                        await _fatal_pipeline_error(
                            "Max reconnect attempts reached for stream"
                        )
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
                detection_state["last"] = []
                motion_prev_gray_rt: np.ndarray | None = None
                ai_task: asyncio.Task[None] | None = None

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
                    await _confirm_running_once()

                    if not stream_fps_limiter.should_process():
                        # Avoid a tight cap.read loop when camera FPS ≫ target_fps.
                        await asyncio.sleep(0.002)
                        continue

                    skip_motion, motion_prev_gray_rt = _motion_gate_should_skip_cascade(
                        ai_config, motion_prev_gray_rt, frame
                    )

                    dets_draw = apply_annotation_overrides(
                        detection_state["last"],
                        ai_config,
                    )
                    do_clip_push = clip_fps_limiter.should_process()
                    stream_on = await _stream_has_viewers()
                    # A display frame is needed for the WS stream (only when watched)
                    # OR the MediaMTX/WebRTC publisher (whenever enabled — its viewers
                    # watch via WHEP and don't subscribe to the stream channel).
                    need_stream_frame = stream_on or mediamtx_enabled
                    # draw_bounding_boxes is heavy (PIL text + full-frame color
                    # convert). Only draw when a frame needs it: the clip buffer this
                    # tick, or a baked (non-overlay) display frame.
                    need_draw = do_clip_push or (need_stream_frame and not overlay_mode)
                    annotated = (
                        await asyncio.to_thread(draw_bounding_boxes, frame, dets_draw)
                        if need_draw
                        else None
                    )

                    if do_clip_push and annotated is not None:
                        clip_buffer.push(annotated.copy())

                    stream_frame = None
                    if need_stream_frame:
                        stream_frame = frame.copy() if overlay_mode else annotated

                    if stream_on and stream_frame is not None:
                        # imencode is CPU-bound but releases the GIL — run it off
                        # the event loop so concurrent pipelines encode in parallel
                        # instead of serializing on the single loop thread.
                        frame_bytes = await asyncio.to_thread(
                            frame_to_bytes, stream_frame, stream_jpeg_q
                        )
                        await redis_client.publish(stream_channel, frame_bytes)

                    if (
                        ai_fps_limiter.should_process()
                        and is_within_schedule(ai_config.get("schedule"))
                        and not skip_motion
                    ):
                        if ai_task is None or ai_task.done():
                            if ai_task is not None:
                                with contextlib.suppress(Exception):
                                    ai_task.result()
                            ai_task = asyncio.create_task(
                                _run_ai_pass(
                                    frame.copy(),
                                    frame_count,
                                    rtsp_cap=cap,
                                )
                            )
                            ai_pass_count += 1
                    if mediamtx_enabled and stream_frame is not None:
                        _ensure_mediamtx_publisher(stream_frame)
                        if mediamtx_publisher is not None:
                            mediamtx_publisher.write_frame(stream_frame)
                    frame_count += 1

                    await asyncio.sleep(0)

                await _cancel_ai_task(ai_task)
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
        # Browser path may exit while models are still loading — don't leak the thread.
        if not load_task.done():
            load_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await load_task
        elif loaded_models is None and not load_task.cancelled():
            # Completed while we were shutting down — take ownership for release below.
            with contextlib.suppress(Exception):
                loaded_models = load_task.result()
        if cap is not None and cap.isOpened():
            cap.release()
        if mediamtx_publisher is not None:
            try:
                mediamtx_publisher.stop()
            except Exception:
                logger.exception(
                    "MediaMTX publisher cleanup failed (pipeline=%s)", pipeline_id
                )
        if loaded_models is not None:
            for entry in loaded_models.values():
                rel = entry.get("_release")
                if rel is not None:
                    rel()
                else:
                    m = entry.get("model")
                    if m and hasattr(m, "unload"):
                        m.unload()
        # Drop the FPS gauge series so a stopped pipeline doesn't report a
        # frozen last value forever.
        with contextlib.suppress(KeyError):
            worker_metrics.pipeline_fps.remove(pipeline_id)
        if not skip_final_stop_publish:
            try:
                from worker.main import WORKER_ID
                from worker.pipeline_status_sync import persist_pipeline_row_status

                await persist_pipeline_row_status(
                    pipeline_id,
                    "stopped",
                    is_active=False,
                    worker_id=WORKER_ID,
                )
            except Exception:
                logger.exception(
                    "Failed to persist pipeline stopped status pipeline_id=%s",
                    pipeline_id,
                )
            await _publish_status("PIPELINE_STOPPED")
        logger.info("Pipeline %s stopped after %d frames", pipeline_id, frame_count)
