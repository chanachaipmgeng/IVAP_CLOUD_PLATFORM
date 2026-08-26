"""Supervised event consumer: Redis wait + restart counter."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import pytest

from app.services import event_consumer as ec


@pytest.mark.asyncio
async def test_wait_for_redis_retries_then_succeeds() -> None:
    redis = AsyncMock()
    redis.ping = AsyncMock(side_effect=[ConnectionError("down"), True])

    await ec._wait_for_redis(redis, label="event", initial_delay=0.01, max_delay=0.02)

    assert redis.ping.await_count == 2


@pytest.mark.asyncio
async def test_supervised_consumer_increments_restart_metric() -> None:
    redis = AsyncMock()
    redis.ping = AsyncMock(return_value=True)
    before = ec.consumer_restarts_total.labels(consumer="event")._value.get()

    calls = {"n": 0}

    async def boom_then_cancel() -> None:
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("boom")
        raise asyncio.CancelledError()

    task = asyncio.create_task(
        ec._run_supervised_consumer(
            "event",
            boom_then_cancel,
            redis,
            initial_delay=0.01,
            max_delay=0.02,
        )
    )
    with pytest.raises(asyncio.CancelledError):
        await task

    after = ec.consumer_restarts_total.labels(consumer="event")._value.get()
    assert after >= before + 1
    assert calls["n"] >= 2
