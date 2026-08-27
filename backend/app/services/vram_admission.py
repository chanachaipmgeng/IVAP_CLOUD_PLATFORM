"""VRAM-aware pipeline start admission (fail-open when disabled / no GPU workers).

Workers publish ``cuda_free_mb`` on ``ai_vision:worker_heartbeat:*``. When
``VRAM_ADMISSION_MIN_MB`` > 0, ``start_pipeline`` rejects if every fresh CUDA
worker reports free VRAM below the threshold.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any

import redis.asyncio as aioredis

from app.core.config import get_settings
from app.core.exceptions import BadRequestException

logger = logging.getLogger(__name__)

WORKER_HEARTBEAT_PREFIX = "ai_vision:worker_heartbeat:"
# Heartbeat TTL is 45s; ignore stale payloads older than this.
_HEARTBEAT_MAX_AGE_SEC = 45.0


async def assert_vram_allows_start(redis_client: aioredis.Redis) -> None:
    settings = get_settings()
    min_mb = int(getattr(settings, "VRAM_ADMISSION_MIN_MB", 0) or 0)
    if min_mb <= 0:
        return

    keys = [k async for k in redis_client.scan_iter(match=f"{WORKER_HEARTBEAT_PREFIX}*", count=50)]
    if not keys:
        logger.debug("VRAM admission skipped — no worker heartbeats")
        return

    now = time.time()
    cuda_free: list[float] = []
    for key in keys:
        raw = await redis_client.get(key)
        if not raw:
            continue
        try:
            payload: dict[str, Any] = json.loads(raw)
        except (TypeError, ValueError, json.JSONDecodeError):
            continue
        ts = float(payload.get("timestamp") or 0)
        if ts and (now - ts) > _HEARTBEAT_MAX_AGE_SEC:
            continue
        if "cuda_free_mb" not in payload:
            continue
        try:
            cuda_free.append(float(payload["cuda_free_mb"]))
        except (TypeError, ValueError):
            continue

    if not cuda_free:
        # CPU workers / cold start — fail open.
        logger.debug("VRAM admission skipped — no cuda_free_mb in heartbeats")
        return

    best = max(cuda_free)
    if best < min_mb:
        raise BadRequestException(
            detail=(
                f"Insufficient GPU memory to start pipeline "
                f"(free={best:.0f} MiB, required>={min_mb} MiB)"
            )
        )
