"""Video capture open/prime/release helpers for pipeline runners."""

from __future__ import annotations

import contextlib
import time
from collections.abc import Callable
from typing import Any

import cv2
import numpy as np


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


def _video_capture_read(cap: cv2.VideoCapture) -> tuple[bool, Any]:
    """Sync wrapper so ``cap.read()`` can run in ``asyncio.to_thread`` (does not block other pipelines)."""
    return cap.read()


def _jpeg_to_frame(raw: bytes | str | memoryview) -> np.ndarray | None:
    b = raw if isinstance(raw, bytes) else bytes(raw)
    return cv2.imdecode(np.frombuffer(b, dtype=np.uint8), cv2.IMREAD_COLOR)
