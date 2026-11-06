"""Pipeline orchestrator — capture / inference / emit / stream helpers live in sibling modules.

Public entrypoint: ``run_pipeline``. Underscored helpers are re-exported for tests
and for ``camera_preview_runner`` which imports ``_sync_open_capture_prime``.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import time
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import cv2
import numpy as np
import redis.asyncio as aioredis

from app.utils.browser_feed import parse_browser_feed_id
from worker import kafka_publisher
from worker import metrics as worker_metrics
from worker.mediamtx_publisher import MediaMTXPublisher
from worker.mediamtx_publisher import is_publish_enabled as is_mediamtx_publish_enabled
from worker.object_tracker import (
    ObjectTracker,
    build_detection_metadata,
)
from worker.pipeline_capture import (
    _jpeg_to_frame,
    _release_capture_safely,
    _sync_open_capture_prime,
    _video_capture_read,
    open_video_capture,
)
from worker.pipeline_emit import _event_media_flags
from worker.pipeline_inference import (
    _CUSTOM_LOGIC_STATE,
    _expand_cascade_models_config,
    _load_models,
    _load_single_model,
    _run_cascading_inference,
)
from worker.pipeline_stream import (
    BROWSER_INGEST_QUEUE_PREFIX,
    EVENT_CHANNEL,
    EVENT_COOLDOWN_KEY_PREFIX,
    EVENTS_STREAM_KEY,
    STREAM_CHANNEL_PREFIX,
    STREAM_META_CHANNEL_PREFIX,
    _bbox_overlay_enabled,
    _motion_gate_should_skip_cascade,
    _motion_small_gray,
    _stream_jpeg_quality,
)
from worker.utils import (
    FPSLimiter,
    FrameRingBuffer,
    apply_annotation_overrides,
    derive_non_face_event_type,
    detections_triggering_event,
    draw_bounding_boxes,
    filter_detections_by_roi,
    frame_to_bytes,
    is_within_schedule,
    should_trigger_event,
    write_clip,
)

logger = logging.getLogger(__name__)

# Re-exports for tests / sibling runners (stable import paths).
__all__ = [
    "BROWSER_INGEST_QUEUE_PREFIX",
    "EVENTS_STREAM_KEY",
    "EVENT_CHANNEL",
    "EVENT_COOLDOWN_KEY_PREFIX",
    "STREAM_CHANNEL_PREFIX",
    "STREAM_META_CHANNEL_PREFIX",
    "_CUSTOM_LOGIC_STATE",
    "_bbox_overlay_enabled",
    "_event_media_flags",
    "_expand_cascade_models_config",
    "_load_models",
    "_load_single_model",
    "_motion_gate_should_skip_cascade",
    "_motion_small_gray",
    "_release_capture_safely",
    "_run_cascading_inference",
    "_stream_jpeg_quality",
    "_sync_open_capture_prime",
    "open_video_capture",
    "run_pipeline",
]


async def run_pipeline(
    task: dict[str, Any],
    redis_client: aioredis.Redis,
    stop_event: asyncio.Event,
) -> None:
    pipeline_id = task["pipeline_id"]
    rtsp_url = task.get("camera_stream_url") or task.get("camera_rtsp_url", "")
    model_type = task.get("model_type", "yolov8")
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
