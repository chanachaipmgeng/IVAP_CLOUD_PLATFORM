"""RedisService helpers + queue/pub methods against a lightweight fake client."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services import redis_service as rs
from app.services.redis_service import RedisService


def test_redis_key_helpers():
    assert rs.camera_preview_stream_channel("s1").endswith("s1")
    assert rs.camera_preview_latest_key("s1").endswith("s1")
    assert rs.browser_feed_meta_key("f1").endswith("f1")
    assert rs.browser_ingest_queue_key("f1").endswith("f1")


@pytest.mark.asyncio
async def test_redis_service_queues_and_status():
    client = AsyncMock()
    client.rpush = AsyncMock(return_value=1)
    client.blpop = AsyncMock(return_value=(b"q", b"payload"))
    client.set = AsyncMock()
    client.get = AsyncMock(return_value=b"running")
    client.publish = AsyncMock()
    client.sadd = AsyncMock()
    client.expire = AsyncMock()
    client.delete = AsyncMock()
    client.lpush = AsyncMock()
    client.ltrim = AsyncMock()

    svc = RedisService(client)
    await svc.enqueue_task("t")
    await svc.enqueue_export_job("e1")
    await svc.enqueue_integration_delivery("d1")
    await svc.stage_integration_batch("ep1", "d2")
    assert await svc.dequeue_task() == "payload"
    client.blpop = AsyncMock(return_value=None)
    assert await svc.dequeue_task() is None
    assert await svc.dequeue_integration_batch_flush() is None

    await svc.publish_frame("p1", b"jpeg")
    await svc.publish_stream_meta("p1", "{}")
    await svc.publish_event("{}")
    await svc.set_pipeline_status("p1", "running")
    assert await svc.get_pipeline_status("p1") == "running"
    client.get = AsyncMock(return_value=None)
    assert await svc.get_pipeline_status("p1") is None

    await svc.set_browser_feed_meta("f1", "c", "cam")
    await svc.refresh_browser_feed_meta_ttl("f1")
    client.get = AsyncMock(return_value=b'{"company_id":"c"}')
    assert (await svc.get_browser_feed_meta("f1"))["company_id"] == "c"
    client.get = AsyncMock(return_value=b"not-json")
    assert await svc.get_browser_feed_meta("f1") is None
    await svc.delete_browser_feed_meta("f1")
    await svc.push_browser_ingest_jpeg("f1", b"\xff\xd8")


@pytest.mark.asyncio
async def test_redis_service_subscribe_events():
    pubsub = MagicMock()
    pubsub.subscribe = AsyncMock()
    pubsub.unsubscribe = AsyncMock()
    pubsub.close = AsyncMock()

    async def _listen():
        yield {"type": "subscribe", "data": 1}
        yield {"type": "message", "data": b'{"ok":1}'}

    pubsub.listen = _listen
    client = MagicMock()
    client.pubsub = MagicMock(return_value=pubsub)
    svc = RedisService(client)
    out = []
    async for msg in svc.subscribe_events():
        out.append(msg)
        break
    assert out == ['{"ok":1}']
