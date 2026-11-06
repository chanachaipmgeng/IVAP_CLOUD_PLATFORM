"""Pure + FakeRedis helpers for event_consumer (Phase 1 coverage ratchet)."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from redis.exceptions import ResponseError

from app.services import event_consumer as ec


def test_optional_uuid_and_trace_kwargs():
    uid = uuid4()
    assert ec._optional_uuid(str(uid)) == uid
    assert ec._optional_uuid("") is None
    assert ec._optional_uuid("not-a-uuid") is None

    pipe = SimpleNamespace(active_ai_model_version_id=str(uid))
    now = datetime.now(UTC)
    kwargs = ec._event_trace_kwargs(
        {
            "sla_due_at": now.isoformat().replace("+00:00", "Z"),
            "severity": "critical-severity-overflow-value",
            "dedup_key": "d1",
            "assigned_to": str(uid),
        },
        pipe,
    )
    assert kwargs["ai_model_version_id"] == uid
    assert kwargs["assigned_to"] == uid
    assert kwargs["dedup_key"] == "d1"
    assert kwargs["severity"] == "critical-severity-ov"
    assert kwargs["sla_due_at"] is not None

    bad = ec._event_trace_kwargs(
        {"sla_due_at": "nope", "ai_model_version_id": str(uid)}, None
    )
    assert bad["sla_due_at"] is None
    assert bad["ai_model_version_id"] == uid

    with_dt = ec._event_trace_kwargs({"sla_due_at": now}, None)
    assert with_dt["sla_due_at"] is now


def test_dlq_and_ingest_status_helpers():
    env = ec._dlq_envelope('{"a":1}', 2)
    assert env == '{"raw":"{\\"a\\":1}","n":2}'
    assert ec._ingest_dedupe_key("abc") == f"{ec.INGEST_DEDUPE_PREFIX}abc"

    assert ec._ingest_status_is_done(None) is False
    assert ec._ingest_status_is_done(ec.INGEST_STATUS_DONE) is True
    assert ec._ingest_status_is_done(b"1") is True
    assert ec._ingest_status_is_done("done") is True
    assert ec._ingest_status_is_done("1") is True
    assert ec._ingest_status_is_done("no") is False

    assert ec._ingest_status_is_processing(None) is False
    assert ec._ingest_status_is_processing(ec.INGEST_STATUS_PROCESSING) is True
    assert ec._ingest_status_is_processing("processing") is True
    assert ec._ingest_status_is_processing("done") is False


def test_payload_from_stream_fields():
    assert ec._payload_from_stream_fields(None) is None
    assert ec._payload_from_stream_fields({"x": 1}) is None
    assert ec._payload_from_stream_fields({b"payload": b'{"a":1}'}) == '{"a":1}'
    assert ec._payload_from_stream_fields({"payload": '{"b":2}'}) == '{"b":2}'


@pytest.mark.asyncio
async def test_release_and_mark_ingest():
    redis = AsyncMock()
    await ec._release_ingest_slot(None, "x")
    await ec._release_ingest_slot(redis, None)
    redis.delete.assert_not_called()

    await ec._release_ingest_slot(redis, "ing-1")
    redis.delete.assert_awaited()

    redis.delete.side_effect = RuntimeError("redis down")
    await ec._release_ingest_slot(redis, "ing-2")  # swallows

    redis.set = AsyncMock()
    await ec._mark_ingest_complete(None, "x")
    await ec._mark_ingest_complete(redis, None)
    await ec._mark_ingest_complete(redis, "ing-3")
    redis.set.assert_awaited()
    redis.set.side_effect = RuntimeError("down")
    await ec._mark_ingest_complete(redis, "ing-4")


@pytest.mark.asyncio
async def test_prepare_ingest_persist_branches(monkeypatch):
    assert await ec._prepare_ingest_persist(None, {"ingest_id": "a"}) is True
    assert await ec._prepare_ingest_persist(AsyncMock(), {}, skip_dedupe=True) is True
    assert await ec._prepare_ingest_persist(AsyncMock(), {}) is True

    redis = AsyncMock()
    redis.set = AsyncMock(return_value=True)
    assert await ec._prepare_ingest_persist(redis, {"ingest_id": "new"}) is True

    redis.set = AsyncMock(side_effect=RuntimeError("boom"))
    assert await ec._prepare_ingest_persist(redis, {"ingest_id": "err"}) is True

    # Already claimed → poll until done
    redis.set = AsyncMock(return_value=False)
    redis.get = AsyncMock(return_value=ec.INGEST_STATUS_DONE)
    monkeypatch.setattr(ec.asyncio, "sleep", AsyncMock())
    assert await ec._prepare_ingest_persist(redis, {"ingest_id": "done"}) is False

    # Slot expires mid-wait → reclaim
    redis.get = AsyncMock(side_effect=[None, None])
    redis.set = AsyncMock(side_effect=[False, True])
    assert await ec._prepare_ingest_persist(redis, {"ingest_id": "race"}) is True

    # Still processing after loop → skip
    redis.set = AsyncMock(return_value=False)
    redis.get = AsyncMock(return_value=ec.INGEST_STATUS_PROCESSING)
    assert await ec._prepare_ingest_persist(redis, {"ingest_id": "busy"}) is False


@pytest.mark.asyncio
async def test_ensure_events_stream_group():
    redis = AsyncMock()
    redis.xgroup_create = AsyncMock(return_value=True)
    await ec._ensure_events_stream_group(redis)
    redis.xgroup_create.assert_awaited()

    redis.xgroup_create = AsyncMock(
        side_effect=ResponseError("BUSYGROUP Consumer Group name already exists")
    )
    await ec._ensure_events_stream_group(redis)

    redis.xgroup_create = AsyncMock(side_effect=ResponseError("NOGROUP"))
    await ec._ensure_events_stream_group(redis)
