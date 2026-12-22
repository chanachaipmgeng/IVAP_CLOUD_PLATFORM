"""Cancelling the supervised DLQ consumer must stop it, or API shutdown hangs."""

import asyncio

import pytest

from app.services import event_consumer


class _IdleRedis:
    def __init__(self) -> None:
        self.waiting = asyncio.Event()

    async def ping(self) -> bool:
        return True

    async def brpop(self, *_args, **_kwargs):
        self.waiting.set()
        await asyncio.Event().wait()


@pytest.mark.asyncio
async def test_cancel_stops_supervised_dlq_consumer():
    redis = _IdleRedis()
    task = asyncio.create_task(
        event_consumer._run_supervised_consumer(
            "dlq",
            lambda: event_consumer.consume_events_dlq(redis),
            redis,
            initial_delay=0.01,
        )
    )
    await asyncio.wait_for(redis.waiting.wait(), timeout=2)

    task.cancel()
    done, _ = await asyncio.wait({task}, timeout=2)
    stopped = task in done
    task.cancel()

    assert stopped
    assert task.cancelled()
