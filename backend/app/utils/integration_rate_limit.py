"""Per-endpoint outbound rate limiting via Redis fixed window."""

from __future__ import annotations

import os
import time

import redis.asyncio as aioredis

DEFAULT_INTEGRATION_RPS = max(1, int(os.environ.get("INTEGRATION_DEFAULT_RPS", "10")))


async def try_acquire_delivery_slot(
    redis: aioredis.Redis,
    endpoint_id: str,
    *,
    rate_limit_rps: int | None = None,
) -> bool:
    """Return True when a delivery slot is available for this endpoint."""
    limit = max(1, int(rate_limit_rps or DEFAULT_INTEGRATION_RPS))
    window = int(time.time())
    key = f"ai_vision:integration_rl:{endpoint_id}:{window}"
    count = await redis.incr(key)
    if count == 1:
        await redis.expire(key, 2)
    return int(count) <= limit
