"""Lightweight camera preview (no AI) for registration UI."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time

import cv2
import redis.asyncio as aioredis

from worker.pipeline_runner import _sync_open_capture_prime
from worker.utils import FPSLimiter, frame_to_bytes

try:
    from app.services.redis_service import (
        PREVIEW_LATEST_TTL_SECONDS,
        camera_preview_latest_key,
    )
except ImportError:
    # Worker process imports without FastAPI app package layout in some tests.
    PREVIEW_LATEST_TTL_SECONDS = 60

    def camera_preview_latest_key(session_id: str) -> str:
        return f"ai_vision:camera_preview_latest:{session_id}"


logger = logging.getLogger(__name__)

PREVIEW_STREAM_PREFIX = "ai_vision:stream:preview:"
CAMERA_PREVIEW_META_PREFIX = "ai_vision:camera_preview_meta:"
PREVIEW_MAX_SECONDS = 300
PREVIEW_TARGET_FPS = 10
PREVIEW_RTSP_PRIME_SEC = 8.0
# ถ้าเปิดสตรีมไม่ได้ซ้ำ ๆ (เช่น URL ผิด / worker เข้าเครือข่ายกล้องไม่ได้) ให้หยุด ไม่ลูปทุก 2 วินาทีจนครบ PREVIEW_MAX_SECONDS
MAX_CONSECUTIVE_OPEN_FAILURES = 10
OPEN_RETRY_DELAY_SEC = 2.0


async def _mark_preview_open_error(
    redis_client: aioredis.Redis,
    preview_session_id: str,
) -> None:
    """Expose worker open failure to API poll (avoids 30s WS timeout with no context)."""
    key = f"{CAMERA_PREVIEW_META_PREFIX}{preview_session_id}"
    raw = await redis_client.get(key)
    if raw is None:
        return
    data = json.loads(raw.decode() if isinstance(raw, bytes) else raw)
    data["preview_status"] = "error"
    data["preview_error"] = "stream_open_failed"
    await redis_client.set(key, json.dumps(data).encode(), ex=600)


async def _open_capture_async(
    stream_url: str,
    protocol: str | None,
    stop_event: asyncio.Event,
):
    """Same open + RTSP prime path as pipeline_runner (protocol-aware, non-blocking)."""

    def _open():
        return _sync_open_capture_prime(
            stream_url,
            protocol,
            PREVIEW_RTSP_PRIME_SEC,
            stop_event.is_set,
        )

    return await asyncio.to_thread(_open)


async def run_camera_preview(
    preview_session_id: str,
    stream_url: str,
    camera_protocol: str | None,
    redis_client: aioredis.Redis,
    stop_event: asyncio.Event,
) -> None:
    channel = f"{PREVIEW_STREAM_PREFIX}{preview_session_id}"
    limiter = FPSLimiter(PREVIEW_TARGET_FPS)
    deadline = time.monotonic() + PREVIEW_MAX_SECONDS
    cap: cv2.VideoCapture | None = None
    protocol = (camera_protocol or "").strip() or None

    logger.info(
        "Camera preview %s starting for URL len=%d protocol=%s",
        preview_session_id,
        len(stream_url),
        protocol,
    )

    open_failures = 0

    try:
        while not stop_event.is_set() and time.monotonic() < deadline:
            cap = await _open_capture_async(stream_url, protocol, stop_event)
            if cap is None or not cap.isOpened():
                if cap is not None:
                    with contextlib.suppress(Exception):
                        cap.release()
                open_failures += 1
                logger.warning(
                    "Preview %s: failed to open stream (%d/%d)",
                    preview_session_id,
                    open_failures,
                    MAX_CONSECUTIVE_OPEN_FAILURES,
                )
                if open_failures >= MAX_CONSECUTIVE_OPEN_FAILURES:
                    logger.error(
                        "Preview %s: giving up after %d open failures — "
                        "check stream URL, credentials, and that the worker can reach the camera network",
                        preview_session_id,
                        open_failures,
                    )
                    await _mark_preview_open_error(redis_client, preview_session_id)
                    break
                await asyncio.sleep(OPEN_RETRY_DELAY_SEC)
                continue

            open_failures = 0
            error_streak = 0
            while not stop_event.is_set() and time.monotonic() < deadline:
                ret, frame = await asyncio.to_thread(cap.read)
                if not ret or frame is None:
                    error_streak += 1
                    if error_streak > 30:
                        break
                    await asyncio.sleep(0.05)
                    continue

                error_streak = 0
                if not limiter.should_process():
                    continue

                frame_bytes = frame_to_bytes(frame, quality=75)
                await redis_client.publish(channel, frame_bytes)
                await redis_client.set(
                    camera_preview_latest_key(preview_session_id),
                    frame_bytes,
                    ex=PREVIEW_LATEST_TTL_SECONDS,
                )
                await asyncio.sleep(0)

            if cap is not None:
                cap.release()
                cap = None

            if stop_event.is_set() or time.monotonic() >= deadline:
                break
            await asyncio.sleep(1)

    except asyncio.CancelledError:
        logger.info("Camera preview %s cancelled", preview_session_id)
    finally:
        if cap is not None and cap.isOpened():
            cap.release()
        logger.info("Camera preview %s ended", preview_session_id)
