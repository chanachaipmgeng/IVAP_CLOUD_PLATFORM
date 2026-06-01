"""Tests for integration outbound rate limiting."""

from __future__ import annotations

import pytest

from app.utils.integration_rate_limit import try_acquire_delivery_slot


class _FakeRedis:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}

    async def incr(self, key: str) -> int:
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    async def expire(self, key: str, ttl: int) -> None:
        return None


@pytest.mark.asyncio
async def test_rate_limit_blocks_when_exceeded():
    redis = _FakeRedis()
    assert await try_acquire_delivery_slot(redis, "endpoint-1", rate_limit_rps=2)
    assert await try_acquire_delivery_slot(redis, "endpoint-1", rate_limit_rps=2)
    assert not await try_acquire_delivery_slot(redis, "endpoint-1", rate_limit_rps=2)
