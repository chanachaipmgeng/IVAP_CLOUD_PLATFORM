"""Redis-based leader election for singleton background tasks.

Periodic maintenance loops (retention cleanup, partition maintenance, heatmap MV
refresh, drift/silent-failure detectors, …) must run on exactly **one** API
replica — otherwise a horizontally-scaled deployment double-runs them. This
module provides a lightweight leader lock (``SET NX PX`` + safe renew/release)
and a supervisor that starts those tasks only while the lock is held, stopping
them on loss of leadership so another replica can take over within one TTL.

Queue consumers (event/Kafka consumer groups, ``BLPOP`` export/integration
workers) coordinate themselves and are intentionally NOT gated by this.
"""

from __future__ import annotations

import asyncio
import logging
import os
import socket
import uuid
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any

from redis import asyncio as aioredis

if TYPE_CHECKING:
    RedisT = aioredis.Redis[bytes]
else:
    RedisT = aioredis.Redis

logger = logging.getLogger(__name__)

# Compare-and-renew / compare-and-delete so a replica only ever touches a lock
# it still owns (guards against renewing/releasing after a TTL handover).
_RENEW_LUA = """
if redis.call('get', KEYS[1]) == ARGV[1] then
  return redis.call('pexpire', KEYS[1], ARGV[2])
else
  return 0
end
"""
_RELEASE_LUA = """
if redis.call('get', KEYS[1]) == ARGV[1] then
  return redis.call('del', KEYS[1])
else
  return 0
end
"""

# Async callable that starts one background task and returns its handle (or None
# when the task is disabled by a feature flag).
TaskStarter = Callable[[], Awaitable["asyncio.Task[Any] | None"]]


class LeaderLock:
    """A single Redis key acting as a renewable leadership lease."""

    def __init__(self, redis: RedisT, key: str, ttl_ms: int = 30_000):
        self._redis = redis
        self._key = key
        self._ttl_ms = ttl_ms
        # Unique per process so renew/release only ever affect our own lease.
        self._id = (
            f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}".encode()
        )
        self._is_leader = False

    @property
    def is_leader(self) -> bool:
        return self._is_leader

    async def acquire_or_renew(self) -> bool:
        """Try to take or extend leadership. Returns whether we hold it now."""
        try:
            if self._is_leader:
                renewed = await self._redis.eval(  # type: ignore[no-untyped-call]
                    _RENEW_LUA, 1, self._key, self._id, self._ttl_ms
                )
                self._is_leader = bool(renewed)
                if not self._is_leader:
                    # Lost the lease (e.g. a pause past TTL) — try to reclaim now.
                    self._is_leader = bool(
                        await self._redis.set(
                            self._key, self._id, nx=True, px=self._ttl_ms
                        )
                    )
            else:
                self._is_leader = bool(
                    await self._redis.set(self._key, self._id, nx=True, px=self._ttl_ms)
                )
        except Exception:
            # Fail closed: a Redis blip must not let two replicas both lead.
            logger.warning(
                "leader lock %s: redis error, treating as not-leader",
                self._key,
                exc_info=True,
            )
            self._is_leader = False
        return self._is_leader

    async def release(self) -> None:
        try:
            await self._redis.eval(  # type: ignore[no-untyped-call]
                _RELEASE_LUA, 1, self._key, self._id
            )
        except Exception:
            pass
        self._is_leader = False


async def run_leader_gated(
    redis: RedisT,
    key: str,
    starters: list[TaskStarter],
    *,
    ttl_ms: int = 30_000,
    check_interval: float = 10.0,
) -> None:
    """Run ``starters`` only while holding ``key``; restart on re-election.

    Designed to be launched once via ``asyncio.create_task`` from the app
    lifespan. Cancelling this task stops the gated children and releases the
    lock. ``check_interval`` must be comfortably below ``ttl_ms`` so the lease
    is renewed several times per TTL.
    """
    lock = LeaderLock(redis, key, ttl_ms=ttl_ms)
    children: list[asyncio.Task[Any]] = []

    async def _stop_children() -> None:
        nonlocal children
        for t in children:
            t.cancel()
        if children:
            await asyncio.gather(*children, return_exceptions=True)
        children = []

    try:
        while True:
            leader = await lock.acquire_or_renew()
            if leader and not children:
                for start in starters:
                    task = await start()
                    if task is not None:
                        children.append(task)
                logger.info(
                    "leader lock %s acquired — started %d singleton task(s)",
                    key,
                    len(children),
                )
            elif not leader and children:
                logger.info("leader lock %s lost — stopping singleton tasks", key)
                await _stop_children()
            await asyncio.sleep(check_interval)
    except asyncio.CancelledError:
        await _stop_children()
        await lock.release()
        raise
