"""Process-wide Redis pub/sub fanout for live JPEG / stream_meta channels.

Each WebSocket client used to open its own ``pubsub()`` connection (two per
``/ws/stream`` client). Under a video wall / Command Center that multiplies into
Redis connection churn. This hub keeps **one** subscriber per Redis channel and
broadcasts messages to local asyncio queues.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from typing import Any

import redis.asyncio as aioredis

logger = logging.getLogger(__name__)

_MAX_QUEUE = 8  # coalesce: keep only recent frames per local subscriber
_RETRY_BASE_SEC = 1.0
_RETRY_MAX_SEC = 10.0


class _ChannelHub:
    def __init__(self, redis_client: aioredis.Redis, channel: str) -> None:
        self._redis = redis_client
        self.channel = channel
        self.subscribers: set[asyncio.Queue[Any]] = set()
        self._task: asyncio.Task[None] | None = None
        self._pubsub: Any = None

    def add(self, q: asyncio.Queue[Any]) -> None:
        self.subscribers.add(q)
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._run(), name=f"fanout:{self.channel}")

    def remove(self, q: asyncio.Queue[Any]) -> None:
        self.subscribers.discard(q)

    @property
    def empty(self) -> bool:
        return not self.subscribers

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        await self._close_pubsub()

    async def _close_pubsub(self) -> None:
        if self._pubsub is not None:
            with contextlib.suppress(Exception):
                await self._pubsub.unsubscribe(self.channel)
            with contextlib.suppress(Exception):
                await self._pubsub.aclose()
            self._pubsub = None

    async def _run(self) -> None:
        """Keep a pubsub reader alive while subscribers exist (tolerate Redis blips)."""
        delay = _RETRY_BASE_SEC
        while self.subscribers:
            pubsub = self._redis.pubsub()
            self._pubsub = pubsub
            try:
                await pubsub.subscribe(self.channel)
                delay = _RETRY_BASE_SEC  # reset after a successful subscribe
                async for message in pubsub.listen():
                    if not self.subscribers:
                        return
                    if message.get("type") != "message":
                        continue
                    data = message.get("data")
                    dead: list[asyncio.Queue[Any]] = []
                    for q in list(self.subscribers):
                        try:
                            if q.full():
                                with contextlib.suppress(asyncio.QueueEmpty):
                                    q.get_nowait()
                            q.put_nowait(data)
                        except Exception:
                            dead.append(q)
                    for q in dead:
                        self.subscribers.discard(q)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception(
                    "stream fanout reader failed channel=%s — retry in %.1fs",
                    self.channel,
                    delay,
                )
            finally:
                await self._close_pubsub()

            if not self.subscribers:
                return
            await asyncio.sleep(delay)
            delay = min(delay * 2, _RETRY_MAX_SEC)


class StreamFanoutHub:
    def __init__(self, redis_client: aioredis.Redis) -> None:
        self._redis = redis_client
        self._hubs: dict[str, _ChannelHub] = {}
        self._lock = asyncio.Lock()

    async def subscribe(self, channel: str) -> AsyncIterator[Any]:
        q: asyncio.Queue[Any] = asyncio.Queue(maxsize=_MAX_QUEUE)
        async with self._lock:
            hub = self._hubs.get(channel)
            if hub is None:
                hub = _ChannelHub(self._redis, channel)
                self._hubs[channel] = hub
            hub.add(q)
        try:
            while True:
                yield await q.get()
        finally:
            async with self._lock:
                hub = self._hubs.get(channel)
                if hub is None:
                    return
                hub.remove(q)
                if hub.empty:
                    await hub.stop()
                    self._hubs.pop(channel, None)


_hub: StreamFanoutHub | None = None


def get_stream_fanout(redis_client: aioredis.Redis) -> StreamFanoutHub:
    global _hub
    if _hub is None:
        _hub = StreamFanoutHub(redis_client)
    return _hub
