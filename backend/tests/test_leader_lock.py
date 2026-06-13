"""LeaderLock mutual-exclusion / renew / failover (Phase B1).

Uses a tiny in-memory Redis stub implementing exactly the ops LeaderLock needs:
``SET ... NX`` semantics and ``EVAL`` for the compare-and-renew / compare-and-del
Lua scripts. This keeps the test hermetic (no Redis, no fakeredis dependency)
while exercising the real lock logic.
"""

import pytest

from app.core.leader_lock import LeaderLock


class MiniRedis:
    def __init__(self):
        self.store: dict = {}

    async def set(self, key, value, nx=False, px=None):
        if nx and key in self.store:
            return None
        self.store[key] = value
        return True

    async def get(self, key):
        return self.store.get(key)

    async def eval(self, script, numkeys, *args):
        key = args[0]
        argv = args[numkeys:]
        if "pexpire" in script:  # compare-and-renew
            return 1 if self.store.get(key) == argv[0] else 0
        if "del" in script:  # compare-and-release
            if self.store.get(key) == argv[0]:
                del self.store[key]
                return 1
            return 0
        return 0


@pytest.mark.asyncio
async def test_only_one_leader_at_a_time():
    redis = MiniRedis()
    a = LeaderLock(redis, "ivap:leader:test")
    b = LeaderLock(redis, "ivap:leader:test")

    assert await a.acquire_or_renew() is True
    assert a.is_leader is True
    # B cannot take a held lock.
    assert await b.acquire_or_renew() is False
    assert b.is_leader is False


@pytest.mark.asyncio
async def test_leader_renews_and_holds():
    redis = MiniRedis()
    a = LeaderLock(redis, "ivap:leader:test")
    b = LeaderLock(redis, "ivap:leader:test")

    assert await a.acquire_or_renew() is True
    # Renew keeps leadership; B still cannot acquire.
    assert await a.acquire_or_renew() is True
    assert await b.acquire_or_renew() is False


@pytest.mark.asyncio
async def test_failover_after_release():
    redis = MiniRedis()
    a = LeaderLock(redis, "ivap:leader:test")
    b = LeaderLock(redis, "ivap:leader:test")

    assert await a.acquire_or_renew() is True
    await a.release()
    assert a.is_leader is False
    # Now B can take over.
    assert await b.acquire_or_renew() is True


@pytest.mark.asyncio
async def test_release_only_affects_own_lease():
    redis = MiniRedis()
    a = LeaderLock(redis, "ivap:leader:test")
    b = LeaderLock(redis, "ivap:leader:test")

    assert await a.acquire_or_renew() is True
    # B never held it; releasing must not free A's lease.
    await b.release()
    assert await b.acquire_or_renew() is False
    assert await a.acquire_or_renew() is True


@pytest.mark.asyncio
async def test_fails_closed_on_redis_error():
    class BrokenRedis(MiniRedis):
        async def set(self, *a, **k):
            raise RuntimeError("redis down")

    a = LeaderLock(BrokenRedis(), "ivap:leader:test")
    # A Redis blip must never report leadership (two leaders would be worse).
    assert await a.acquire_or_renew() is False
