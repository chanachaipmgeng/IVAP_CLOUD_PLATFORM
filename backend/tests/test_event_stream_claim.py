"""Redis Stream XAUTOCLAIM / gauge helpers for the event consumer."""

import json
from uuid import uuid4

import pytest

from app.services.event_consumer import (
    EVENTS_STREAM_GROUP,
    EVENTS_STREAM_KEY,
    _payload_from_stream_fields,
    _refresh_stream_gauges,
    events_stream_length,
    events_stream_pending,
)
from tests.conftest import _fake_redis


@pytest.mark.asyncio
async def test_xautoclaim_reclaims_pending_from_dead_consumer():
    redis = _fake_redis
    redis._data.pop("_streams", None)

    await redis.xgroup_create(
        EVENTS_STREAM_KEY, EVENTS_STREAM_GROUP, id="0", mkstream=True
    )
    payload = json.dumps(
        {
            "pipeline_id": str(uuid4()),
            "company_id": str(uuid4()),
            "event_type": "detection",
            "ingest_id": str(uuid4()),
        }
    )
    msg_id = await redis.xadd(EVENTS_STREAM_KEY, {"payload": payload})

    # Dead consumer reads (→ pending) but never ACKs.
    rows = await redis.xreadgroup(
        groupname=EVENTS_STREAM_GROUP,
        consumername="api-dead-1",
        streams={EVENTS_STREAM_KEY: ">"},
        count=10,
    )
    assert rows
    assert rows[0][1][0][0] == msg_id

    claimed = await redis.xautoclaim(
        name=EVENTS_STREAM_KEY,
        groupname=EVENTS_STREAM_GROUP,
        consumername="api-live-2",
        min_idle_time=120_000,
        start_id="0-0",
        count=100,
    )
    next_id, messages = claimed[0], claimed[1]
    assert messages
    assert messages[0][0] == msg_id
    fields = messages[0][1]
    assert _payload_from_stream_fields(fields) == payload
    assert next_id is not None

    # Pending still held by the reclaiming consumer until XACK.
    summary = await redis.xpending(EVENTS_STREAM_KEY, EVENTS_STREAM_GROUP)
    assert summary[0] == 1

    await redis.xack(EVENTS_STREAM_KEY, EVENTS_STREAM_GROUP, msg_id)
    summary = await redis.xpending(EVENTS_STREAM_KEY, EVENTS_STREAM_GROUP)
    assert summary[0] == 0


@pytest.mark.asyncio
async def test_refresh_stream_gauges_sets_length_and_pending():
    redis = _fake_redis
    redis._data.pop("_streams", None)
    await redis.xgroup_create(
        EVENTS_STREAM_KEY, EVENTS_STREAM_GROUP, id="0", mkstream=True
    )
    await redis.xadd(EVENTS_STREAM_KEY, {"payload": "{}"})
    await redis.xadd(EVENTS_STREAM_KEY, {"payload": "{}"})
    await redis.xreadgroup(
        groupname=EVENTS_STREAM_GROUP,
        consumername="api-g",
        streams={EVENTS_STREAM_KEY: ">"},
        count=1,
    )

    await _refresh_stream_gauges(redis)

    # Gauge samples — look for the metric value on the default registry.
    length_val = None
    pending_val = None
    for metric in events_stream_length.collect():
        for sample in metric.samples:
            if sample.name == "ai_vision_events_stream_length":
                length_val = sample.value
    for metric in events_stream_pending.collect():
        for sample in metric.samples:
            if sample.name == "ai_vision_events_stream_pending":
                pending_val = sample.value
    assert length_val == 2.0
    assert pending_val == 1.0
