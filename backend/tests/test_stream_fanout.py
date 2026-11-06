"""StreamFanoutHub unit tests with a fake Redis pubsub (no live Redis)."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from app.services import stream_fanout as sf


class _FakePubSub:
    def __init__(self, messages: list[dict[str, Any]]):
        self._messages = list(messages)
        self.unsubscribed = False
        self.closed = False

    async def subscribe(self, channel: str) -> None:
        return None

    async def listen(self):
        for msg in self._messages:
            yield msg
            await asyncio.sleep(0)
        # Keep the reader blocked until cancelled / subscribers empty.
        self._hold = asyncio.Event()
        await self._hold.wait()

    async def unsubscribe(self, channel: str) -> None:
        self.unsubscribed = True

    async def aclose(self) -> None:
        self.closed = True


class _FakeRedis:
    def __init__(self, messages: list[dict[str, Any]] | None = None):
        self._messages = messages or [
            {"type": "subscribe", "data": 1},
            {"type": "message", "data": b"frame-1"},
            {"type": "message", "data": b"frame-2"},
        ]

    def pubsub(self) -> _FakePubSub:
        return _FakePubSub(self._messages)


@pytest.mark.asyncio
async def test_stream_fanout_subscribe_receives_messages():
    sf._hub = None
    redis = _FakeRedis()
    hub = sf.get_stream_fanout(redis)
    assert sf.get_stream_fanout(redis) is hub

    gen = hub.subscribe("ch:test")
    first = await asyncio.wait_for(anext(gen), timeout=2)
    second = await asyncio.wait_for(anext(gen), timeout=2)
    assert first == b"frame-1"
    assert second == b"frame-2"
    await gen.aclose()
    # Hub cleaned when last subscriber leaves
    assert "ch:test" not in hub._hubs


@pytest.mark.asyncio
async def test_channel_hub_drop_when_queue_full():
    redis = _FakeRedis(
        messages=[
            {"type": "message", "data": b"a"},
            {"type": "message", "data": b"b"},
            {"type": "message", "data": b"c"},
        ]
        + [{"type": "message", "data": bytes([i])} for i in range(20)]
    )
    hub = sf._ChannelHub(redis, "busy")
    q: asyncio.Queue[Any] = asyncio.Queue(maxsize=sf._MAX_QUEUE)
    hub.add(q)
    await asyncio.sleep(0.2)
    # Queue should stay bounded
    assert q.qsize() <= sf._MAX_QUEUE
    hub.remove(q)
    await hub.stop()
    assert hub.empty
