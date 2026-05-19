"""Lightweight camera preview (no AI) for registration UI."""

from __future__ import annotations

import asyncio
import logging
import time

import cv2
import redis.asyncio as aioredis

from worker.utils import FPSLimiter, frame_to_bytes

logger = logging.getLogger(__name__)

PREVIEW_STREAM_PREFIX = "ai_vision:stream:preview:"
PREVIEW_MAX_SECONDS = 300
PREVIEW_TARGET_FPS = 10
# ถ้าเปิดสตรีมไม่ได้ซ้ำ ๆ (เช่น URL ผิด / worker เข้าเครือข่ายกล้องไม่ได้) ให้หยุด ไม่ลูปทุก 2 วินาทีจนครบ PREVIEW_MAX_SECONDS
MAX_CONSECUTIVE_OPEN_FAILURES = 10
OPEN_RETRY_DELAY_SEC = 2.0


def _open_video_capture(stream_url: str):
    """Prefer FFmpeg backend for RTSP and HTTP(S) (MJPEG / chunked streams in Docker).

    เมื่อ ``ENABLE_HW_DECODE=1`` จะลอง PyAV + NVDEC ก่อน (Phase 3 plan) แล้ว fallback
    มา OpenCV. คืน adapter ที่มี interface เหมือน cv2.VideoCapture เพื่อให้ caller
    ใช้ ``isOpened()`` / ``read()`` / ``release()`` ได้เหมือนเดิม.
    """
    from worker.hw_video_capture import open_capture
    url = stream_url.strip()
    lower = url.lower()
    proto = "rtsp" if lower.startswith("rtsp") else None
    if lower.startswith(("http://", "https://", "rtmp://")):
        proto = lower.split("://", 1)[0]
    return open_capture(url, proto)


async def run_camera_preview(
    preview_session_id: str,
    stream_url: str,
    redis_client: aioredis.Redis,
    stop_event: asyncio.Event,
) -> None:
    channel = f"{PREVIEW_STREAM_PREFIX}{preview_session_id}"
    limiter = FPSLimiter(PREVIEW_TARGET_FPS)
    deadline = time.monotonic() + PREVIEW_MAX_SECONDS
    cap: cv2.VideoCapture | None = None

    logger.info("Camera preview %s starting for URL len=%d", preview_session_id, len(stream_url))

    open_failures = 0

    try:
        while not stop_event.is_set() and time.monotonic() < deadline:
            cap = _open_video_capture(stream_url)
            if not cap.isOpened():
                try:
                    cap.release()
                except Exception:
                    pass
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
                    break
                await asyncio.sleep(OPEN_RETRY_DELAY_SEC)
                continue

            open_failures = 0
            error_streak = 0
            while not stop_event.is_set() and time.monotonic() < deadline:
                ret, frame = cap.read()
                if not ret or frame is None:
                    error_streak += 1
                    if error_streak > 30:
                        break
                    await asyncio.sleep(0.05)
                    continue

                error_streak = 0
                if not limiter.should_process():
                    continue

                await redis_client.publish(channel, frame_to_bytes(frame, quality=75))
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
