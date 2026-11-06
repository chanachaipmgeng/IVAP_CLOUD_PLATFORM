"""Live stream / motion-gate helpers and Redis channel constants for pipelines."""

from __future__ import annotations

import time
from typing import Any

import cv2
import numpy as np
import redis.asyncio as aioredis

STREAM_CHANNEL_PREFIX = "ai_vision:stream:"
STREAM_META_CHANNEL_PREFIX = "ai_vision:stream_meta:"
EVENT_CHANNEL = "ai_vision:events"
EVENTS_STREAM_KEY = "ai_vision:events_stream"
EVENT_COOLDOWN_KEY_PREFIX = "ai_vision:event_cooldown:"
BROWSER_INGEST_QUEUE_PREFIX = "ai_vision:browser_ingest:"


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


class ViewerGate:
    """Cached ``PUBSUB NUMSUB`` per channel — skip producing when nobody listens."""

    def __init__(
        self,
        redis_client: aioredis.Redis,
        *,
        stream_idle_skip: bool,
        viewer_check_interval: float,
    ) -> None:
        self._redis = redis_client
        self._stream_idle_skip = stream_idle_skip
        self._viewer_check_interval = viewer_check_interval
        self._viewer_cache: dict[str, dict[str, Any]] = {}

    async def channel_has_subscribers(self, channel: str) -> bool:
        if not self._stream_idle_skip:
            return True
        now = time.monotonic()
        st = self._viewer_cache.setdefault(channel, {"ts": 0.0, "on": True})
        if now - st["ts"] >= self._viewer_check_interval:
            st["ts"] = now
            try:
                subs = await self._redis.pubsub_numsub(channel)
                st["on"] = bool(subs) and int(subs[0][1]) > 0
            except Exception:
                st["on"] = True
        return bool(st["on"])
