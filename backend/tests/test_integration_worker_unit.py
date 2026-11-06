"""Unit tests for app.tasks.integration_worker (AsyncMock / fakes, no real Redis)."""

from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import pytest

from app.models.event import Event
from app.models.integration import IntegrationDelivery, IntegrationEndpoint
from app.services.redis_service import (
    INTEGRATION_BATCH_FLUSH_QUEUE,
    INTEGRATION_DELIVERY_QUEUE_KEY,
)
from app.tasks import integration_worker as iw


class _AsyncSessionCtx:
    def __init__(self, db: AsyncMock) -> None:
        self._db = db

    async def __aenter__(self) -> AsyncMock:
        return self._db

    async def __aexit__(self, *args: object) -> bool:
        return False


def _session_local_factory(db: AsyncMock):
    def _factory():
        return _AsyncSessionCtx(db)

    return _factory


def _make_endpoint(**overrides: object) -> SimpleNamespace:
    eid = overrides.pop("id", uuid4())
    base = {
        "id": eid,
        "enabled": True,
        "batch_enabled": True,
        "batch_max_events": 10,
        "batch_flush_seconds": 5,
        "max_attempts": 5,
        "backoff_seconds": 2,
        "rate_limit_rps": None,
        "media_delivery_mode": "url",
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def _mock_spawn_close_coro():
    """integration_worker._spawn passes a coroutine; MagicMock leaves it un-awaited (warns)."""
    return MagicMock(side_effect=lambda coro: coro.close())


@pytest.mark.asyncio
async def test_spawn_runs_coroutine():
    done = asyncio.Event()

    async def _coro():
        done.set()

    iw._spawn(_coro())
    await asyncio.wait_for(done.wait(), timeout=2.0)


@pytest.mark.asyncio
async def test_requeue_and_requeue_batch_flush(monkeypatch):
    sleep_mock = AsyncMock()
    monkeypatch.setattr(iw.asyncio, "sleep", sleep_mock)

    redis_enqueue = AsyncMock()
    mock_redis_svc = MagicMock()
    mock_redis_svc.enqueue_integration_delivery = AsyncMock()
    monkeypatch.setattr(iw, "RedisService", lambda r: mock_redis_svc)

    await iw._requeue(redis_enqueue, str(uuid4()), 3)
    sleep_mock.assert_awaited()
    assert sleep_mock.call_args[0][0] >= 1
    mock_redis_svc.enqueue_integration_delivery.assert_awaited_once()

    sleep_mock.reset_mock()
    ep = str(uuid4())
    await iw._requeue_batch_flush(redis_enqueue, ep, 2)
    redis_enqueue.rpush.assert_awaited_with(INTEGRATION_BATCH_FLUSH_QUEUE, ep)


@pytest.mark.asyncio
async def test_process_delivery_invalid_uuid(monkeypatch):
    db = AsyncMock()
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    await iw._process_delivery(AsyncMock(), "not-a-uuid")
    db.get.assert_not_called()


@pytest.mark.asyncio
async def test_process_delivery_not_found(monkeypatch):
    db = AsyncMock()
    db.get = AsyncMock(return_value=None)
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    did = str(uuid4())
    await iw._process_delivery(AsyncMock(), did)
    db.get.assert_awaited()


@pytest.mark.asyncio
async def test_process_delivery_terminal_status(monkeypatch):
    db = AsyncMock()
    d = SimpleNamespace(status="success")
    db.get = AsyncMock(return_value=d)
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    await iw._process_delivery(AsyncMock(), str(uuid4()))
    assert db.get.await_count == 1


@pytest.mark.asyncio
async def test_process_delivery_missing_endpoint_or_event(monkeypatch):
    eid, epid = uuid4(), uuid4()
    delivery = SimpleNamespace(
        id=uuid4(),
        status="pending",
        integration_endpoint_id=epid,
        event_id=eid,
    )
    db = AsyncMock()
    db.get = AsyncMock(side_effect=[delivery, None, SimpleNamespace()])
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    monkeypatch.setattr(iw, "_spawn", _mock_spawn_close_coro())
    await iw._process_delivery(AsyncMock(), str(delivery.id))
    # second branch: endpoint ok, event missing
    delivery2 = SimpleNamespace(
        id=uuid4(),
        status="pending",
        integration_endpoint_id=epid,
        event_id=eid,
    )
    endpoint = _make_endpoint(id=epid)

    async def _get2(model, oid):
        if model is IntegrationDelivery:
            return delivery2
        if model is IntegrationEndpoint:
            return endpoint
        if model is Event:
            return None
        return None

    db.get = AsyncMock(side_effect=_get2)
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    await iw._process_delivery(AsyncMock(), str(delivery2.id))
    assert delivery2.status == "dead_letter"


@pytest.mark.asyncio
async def test_process_delivery_endpoint_disabled(monkeypatch):
    eid, epid = uuid4(), uuid4()
    delivery = SimpleNamespace(
        id=uuid4(),
        status="pending",
        integration_endpoint_id=epid,
        event_id=eid,
    )
    endpoint = _make_endpoint(id=epid, enabled=False)
    event = SimpleNamespace(id=eid)

    async def _get(model, oid):
        if model is IntegrationDelivery:
            return delivery
        if model is IntegrationEndpoint:
            return endpoint
        if model is Event:
            return event
        return None

    db = AsyncMock()
    db.get = AsyncMock(side_effect=_get)
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    await iw._process_delivery(AsyncMock(), str(delivery.id))
    assert delivery.status == "failed"
    assert delivery.error_detail == "Endpoint disabled"


@pytest.mark.asyncio
async def test_process_delivery_next_retry_future(monkeypatch):
    future = datetime.now(UTC) + timedelta(seconds=120)
    eid, epid = uuid4(), uuid4()
    delivery = SimpleNamespace(
        id=uuid4(),
        status="pending",
        integration_endpoint_id=epid,
        event_id=eid,
        next_retry_at=future,
    )
    endpoint = _make_endpoint(id=epid)
    event = SimpleNamespace(id=eid)

    async def _get(model, oid):
        if model is IntegrationDelivery:
            return delivery
        if model is IntegrationEndpoint:
            return endpoint
        if model is Event:
            return event
        return None

    db = AsyncMock()
    db.get = AsyncMock(side_effect=_get)
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    spawn = _mock_spawn_close_coro()
    monkeypatch.setattr(iw, "_spawn", spawn)
    monkeypatch.setattr(
        iw, "try_acquire_delivery_slot", AsyncMock(return_value=True)
    )
    await iw._process_delivery(AsyncMock(), str(delivery.id))
    spawn.assert_called_once()


@pytest.mark.asyncio
async def test_process_delivery_rate_limit_requeue(monkeypatch):
    eid, epid = uuid4(), uuid4()
    delivery = SimpleNamespace(
        id=uuid4(),
        status="pending",
        integration_endpoint_id=epid,
        event_id=eid,
        next_retry_at=None,
    )
    endpoint = _make_endpoint(id=epid)
    event = SimpleNamespace(id=eid)

    async def _get(model, oid):
        if model is IntegrationDelivery:
            return delivery
        if model is IntegrationEndpoint:
            return endpoint
        if model is Event:
            return event
        return None

    db = AsyncMock()
    db.get = AsyncMock(side_effect=_get)
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    monkeypatch.setattr(iw, "try_acquire_delivery_slot", AsyncMock(return_value=False))
    spawn = _mock_spawn_close_coro()
    monkeypatch.setattr(iw, "_spawn", spawn)
    await iw._process_delivery(AsyncMock(), str(delivery.id))
    assert delivery.status == "pending"
    spawn.assert_called_once()


@pytest.mark.asyncio
async def test_process_delivery_success(monkeypatch):
    eid, epid = uuid4(), uuid4()
    delivery = SimpleNamespace(
        id=uuid4(),
        status="pending",
        integration_endpoint_id=epid,
        event_id=eid,
        next_retry_at=None,
        attempt_count=0,
        idempotency_key="idem-1",
    )
    endpoint = _make_endpoint(id=epid)
    event = SimpleNamespace(id=eid)

    async def _get(model, oid):
        if model is IntegrationDelivery:
            return delivery
        if model is IntegrationEndpoint:
            return endpoint
        if model is Event:
            return event
        return None

    db = AsyncMock()
    db.get = AsyncMock(side_effect=_get)
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    monkeypatch.setattr(iw, "try_acquire_delivery_slot", AsyncMock(return_value=True))
    monkeypatch.setattr(
        iw.integration_service,
        "build_outbound_payload",
        MagicMock(return_value=({"c": 1}, {"out": True})),
    )
    monkeypatch.setattr(
        iw.integration_media,
        "prepare_outbound_media",
        AsyncMock(return_value=({"out": True}, [])),
    )
    monkeypatch.setattr(
        iw.integration_service,
        "send_outbound_delivery",
        AsyncMock(return_value=(True, 200, "{}", None, 12.0)),
    )
    mark_ok = MagicMock()
    monkeypatch.setattr(iw.integration_service, "mark_delivery_success", mark_ok)
    await iw._process_delivery(AsyncMock(), str(delivery.id))
    mark_ok.assert_called_once()


@pytest.mark.asyncio
async def test_process_delivery_failure_retry(monkeypatch):
    eid, epid = uuid4(), uuid4()
    delivery = SimpleNamespace(
        id=uuid4(),
        status="pending",
        integration_endpoint_id=epid,
        event_id=eid,
        next_retry_at=None,
        attempt_count=0,
        idempotency_key=None,
    )
    endpoint = _make_endpoint(id=epid, max_attempts=5)
    event = SimpleNamespace(id=eid)

    async def _get(model, oid):
        if model is IntegrationDelivery:
            return delivery
        if model is IntegrationEndpoint:
            return endpoint
        if model is Event:
            return event
        return None

    db = AsyncMock()
    db.get = AsyncMock(side_effect=_get)
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    monkeypatch.setattr(iw, "try_acquire_delivery_slot", AsyncMock(return_value=True))
    monkeypatch.setattr(
        iw.integration_service,
        "build_outbound_payload",
        MagicMock(return_value=({}, {"x": 1})),
    )
    monkeypatch.setattr(
        iw.integration_media,
        "prepare_outbound_media",
        AsyncMock(return_value=({"x": 1}, [])),
    )
    monkeypatch.setattr(
        iw.integration_service,
        "send_outbound_delivery",
        AsyncMock(return_value=(False, 500, "err", "boom", 3.0)),
    )
    mark_fail = MagicMock()
    monkeypatch.setattr(iw.integration_service, "mark_delivery_failure", mark_fail)
    spawn = _mock_spawn_close_coro()
    monkeypatch.setattr(iw, "_spawn", spawn)
    await iw._process_delivery(AsyncMock(), str(delivery.id))
    assert delivery.status == "pending"
    spawn.assert_called_once()


@pytest.mark.asyncio
async def test_process_delivery_failure_dead_letter(monkeypatch):
    eid, epid = uuid4(), uuid4()
    delivery = SimpleNamespace(
        id=uuid4(),
        status="pending",
        integration_endpoint_id=epid,
        event_id=eid,
        next_retry_at=None,
        attempt_count=4,
        idempotency_key="k",
    )
    endpoint = _make_endpoint(id=epid, max_attempts=5)
    event = SimpleNamespace(id=eid)

    async def _get(model, oid):
        if model is IntegrationDelivery:
            return delivery
        if model is IntegrationEndpoint:
            return endpoint
        if model is Event:
            return event
        return None

    db = AsyncMock()
    db.get = AsyncMock(side_effect=_get)
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    monkeypatch.setattr(iw, "try_acquire_delivery_slot", AsyncMock(return_value=True))
    monkeypatch.setattr(
        iw.integration_service,
        "build_outbound_payload",
        MagicMock(return_value=({}, {"x": 1})),
    )
    monkeypatch.setattr(
        iw.integration_media,
        "prepare_outbound_media",
        AsyncMock(return_value=({"x": 1}, [])),
    )
    monkeypatch.setattr(
        iw.integration_service,
        "send_outbound_delivery",
        AsyncMock(return_value=(False, 500, "e", "fail", 1.0)),
    )
    monkeypatch.setattr(iw.integration_service, "mark_delivery_failure", MagicMock())
    await iw._process_delivery(AsyncMock(), str(delivery.id))
    assert delivery.status == "dead_letter"


@pytest.mark.asyncio
async def test_process_batch_flush_invalid_endpoint_id(monkeypatch):
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", MagicMock())
    redis = AsyncMock()
    await iw._process_batch_flush(redis, "not-uuid")


@pytest.mark.asyncio
async def test_process_batch_flush_endpoint_none_or_disabled(monkeypatch):
    epid = str(uuid4())
    redis = AsyncMock()
    redis.delete = AsyncMock()
    redis.srem = AsyncMock()

    db = AsyncMock()
    db.get = AsyncMock(return_value=None)
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    await iw._process_batch_flush(redis, epid)
    redis.delete.assert_awaited()

    db.get = AsyncMock(return_value=_make_endpoint(id=UUID(epid), enabled=False))
    await iw._process_batch_flush(redis, epid)


@pytest.mark.asyncio
async def test_process_batch_flush_zero_length(monkeypatch):
    epid = str(uuid4())
    redis = AsyncMock()
    redis.llen = AsyncMock(return_value=0)
    redis.srem = AsyncMock()
    db = AsyncMock()
    db.get = AsyncMock(return_value=_make_endpoint(id=UUID(epid)))
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    await iw._process_batch_flush(redis, epid)
    redis.srem.assert_awaited()


@pytest.mark.asyncio
async def test_process_batch_flush_early_requeue(monkeypatch):
    epid = str(uuid4())
    redis = AsyncMock()
    redis.llen = AsyncMock(return_value=3)
    redis.get = AsyncMock(return_value=str(time.time()).encode())
    endpoint = _make_endpoint(
        id=UUID(epid),
        batch_max_events=100,
        batch_flush_seconds=300,
    )
    db = AsyncMock()
    db.get = AsyncMock(return_value=endpoint)
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    spawn = _mock_spawn_close_coro()
    monkeypatch.setattr(iw, "_spawn", spawn)
    await iw._process_batch_flush(redis, epid)
    spawn.assert_called_once()


@pytest.mark.asyncio
async def test_process_batch_flush_rate_limit_denied(monkeypatch):
    epid = str(uuid4())
    since_ts = time.time() - 100.0
    redis = AsyncMock()
    redis.llen = AsyncMock(return_value=20)
    redis.get = AsyncMock(return_value=str(since_ts).encode())
    endpoint = _make_endpoint(id=UUID(epid), batch_max_events=10)
    db = AsyncMock()
    db.get = AsyncMock(return_value=endpoint)
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    monkeypatch.setattr(iw, "try_acquire_delivery_slot", AsyncMock(return_value=False))
    spawn = _mock_spawn_close_coro()
    monkeypatch.setattr(iw, "_spawn", spawn)
    await iw._process_batch_flush(redis, epid)
    spawn.assert_called_once()


@pytest.mark.asyncio
async def test_process_batch_flush_success_and_failure_paths(monkeypatch):
    epid = uuid4()
    epid_s = str(epid)
    d1, d2 = uuid4(), uuid4()
    e1, e2 = uuid4(), uuid4()

    del_keep = SimpleNamespace(
        id=d1,
        status="pending",
        event_id=e1,
        attempt_count=0,
        integration_endpoint_id=epid,
    )
    del_fail = SimpleNamespace(
        id=d2,
        status="pending",
        event_id=e2,
        attempt_count=0,
        integration_endpoint_id=epid,
    )

    endpoint = _make_endpoint(id=epid, batch_max_events=50, max_attempts=5)

    ev1 = SimpleNamespace(id=e1)
    ev2 = SimpleNamespace(id=e2)

    async def _get(model, oid):
        if model is IntegrationEndpoint and oid == epid:
            return endpoint
        if model is IntegrationDelivery:
            if oid == d1:
                return del_keep
            if oid == d2:
                return del_fail
        if model is Event:
            if oid == e1:
                return ev1
            if oid == e2:
                return ev2
        return None

    redis = AsyncMock()
    redis.llen = AsyncMock(side_effect=[2, 0])
    redis.get = AsyncMock(return_value=str(time.time() - 1000.0).encode())
    redis.lrange = AsyncMock(
        return_value=[str(d1).encode("utf-8"), str(d2).encode("utf-8")]
    )
    redis.ltrim = AsyncMock()
    redis.delete = AsyncMock()
    redis.srem = AsyncMock()
    redis.set = AsyncMock()
    redis.rpush = AsyncMock()

    db = AsyncMock()
    db.get = AsyncMock(side_effect=_get)
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    monkeypatch.setattr(iw, "try_acquire_delivery_slot", AsyncMock(return_value=True))
    monkeypatch.setattr(
        iw.integration_service,
        "build_outbound_payload",
        MagicMock(return_value=({}, {"e": str(d1)})),
    )
    monkeypatch.setattr(
        iw.integration_media,
        "prepare_outbound_media",
        AsyncMock(return_value=({"e": str(d1)}, [])),
    )

    async def _send(*args, **kwargs):
        body = kwargs.get("payload") or args
        return (True, 200, "ok", None, 5.0)

    monkeypatch.setattr(
        iw.integration_service, "send_outbound_delivery", AsyncMock(side_effect=_send)
    )
    mark_ok = MagicMock()
    monkeypatch.setattr(iw.integration_service, "mark_delivery_success", mark_ok)
    monkeypatch.setattr(iw.integration_service, "mark_delivery_failure", MagicMock())
    with patch("app.services.integration_mapper.build_batch_envelope") as m_env:
        m_env.return_value = {"batch_id": "b1", "events": []}
        await iw._process_batch_flush(redis, epid_s)
    assert mark_ok.call_count == 2

    # failure + per-delivery dead letter / retry
    del_keep2 = SimpleNamespace(
        id=d1,
        status="pending",
        event_id=e1,
        attempt_count=4,
        integration_endpoint_id=epid,
    )
    del_fail2 = SimpleNamespace(
        id=d2,
        status="pending",
        event_id=e2,
        attempt_count=4,
        integration_endpoint_id=epid,
    )

    async def _get2(model, oid):
        if model is IntegrationEndpoint and oid == epid:
            return endpoint
        if model is IntegrationDelivery:
            if oid == d1:
                return del_keep2
            if oid == d2:
                return del_fail2
        if model is Event:
            return ev1 if oid == e1 else ev2
        return None

    db.get = AsyncMock(side_effect=_get2)

    async def _send_fail(*args, **kwargs):
        return (False, 500, "x", "batch failed", 2.0)

    monkeypatch.setattr(
        iw.integration_service,
        "send_outbound_delivery",
        AsyncMock(side_effect=_send_fail),
    )
    mark_fail = MagicMock()
    monkeypatch.setattr(iw.integration_service, "mark_delivery_failure", mark_fail)
    redis.llen = AsyncMock(side_effect=[2, 0])
    with patch("app.services.integration_mapper.build_batch_envelope") as m_env:
        m_env.return_value = {"batch_id": "b2", "events": []}
        await iw._process_batch_flush(redis, epid_s)
    assert mark_fail.call_count == 2
    assert del_keep2.status == "dead_letter"
    assert del_fail2.status == "dead_letter"


@pytest.mark.asyncio
async def test_process_batch_flush_no_deliveries_after_filter(monkeypatch):
    epid = uuid4()
    did = uuid4()
    redis = AsyncMock()
    redis.llen = AsyncMock(side_effect=[1, 0])
    redis.get = AsyncMock(return_value=str(time.time() - 1000.0).encode())
    redis.lrange = AsyncMock(return_value=[str(did).encode()])
    redis.ltrim = AsyncMock()
    redis.delete = AsyncMock()
    redis.srem = AsyncMock()

    endpoint = _make_endpoint(id=epid)

    async def _get(model, oid):
        if model is IntegrationEndpoint:
            return endpoint
        if model is IntegrationDelivery:
            return SimpleNamespace(
                id=did,
                status="success",
                event_id=uuid4(),
            )
        return None

    db = AsyncMock()
    db.get = AsyncMock(side_effect=_get)
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    monkeypatch.setattr(iw, "try_acquire_delivery_slot", AsyncMock(return_value=True))
    await iw._process_batch_flush(redis, str(epid))


@pytest.mark.asyncio
async def test_process_batch_remaining_batch(monkeypatch):
    """After trim, remaining > 0 updates since key and re-queues flush."""
    epid = uuid4()
    d1 = uuid4()
    e1 = uuid4()
    endpoint = _make_endpoint(id=epid)
    delivery = SimpleNamespace(
        id=d1,
        status="pending",
        event_id=e1,
        attempt_count=0,
        integration_endpoint_id=epid,
    )
    event = SimpleNamespace(id=e1)

    async def _get(model, oid):
        if model is IntegrationEndpoint:
            return endpoint
        if model is IntegrationDelivery:
            return delivery
        if model is Event:
            return event
        return None

    redis = AsyncMock()
    redis.llen = AsyncMock(side_effect=[50, 40])
    redis.get = AsyncMock(return_value=str(time.time() - 1000.0).encode())
    redis.lrange = AsyncMock(return_value=[str(d1).encode()])
    redis.ltrim = AsyncMock()
    redis.set = AsyncMock()
    redis.rpush = AsyncMock()

    db = AsyncMock()
    db.get = AsyncMock(side_effect=_get)
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session_local_factory(db))
    monkeypatch.setattr(iw, "try_acquire_delivery_slot", AsyncMock(return_value=True))
    monkeypatch.setattr(
        iw.integration_service,
        "build_outbound_payload",
        MagicMock(return_value=({}, {"a": 1})),
    )
    monkeypatch.setattr(
        iw.integration_media,
        "prepare_outbound_media",
        AsyncMock(return_value=({"a": 1}, [])),
    )
    monkeypatch.setattr(
        iw.integration_service,
        "send_outbound_delivery",
        AsyncMock(return_value=(True, 200, "", None, 1.0)),
    )
    monkeypatch.setattr(iw.integration_service, "mark_delivery_success", MagicMock())
    with patch("app.services.integration_mapper.build_batch_envelope") as m_env:
        m_env.return_value = {"batch_id": "b-rem", "events": [{"a": 1}]}
        await iw._process_batch_flush(redis, str(epid))
    redis.set.assert_awaited()
    redis.rpush.assert_awaited()


@pytest.mark.asyncio
async def test_loop_flush_then_cancelled(monkeypatch):
    redis = AsyncMock()
    monkeypatch.setattr(
        iw.RedisService,
        "dequeue_integration_batch_flush",
        AsyncMock(side_effect=[str(uuid4()), asyncio.CancelledError()]),
    )
    monkeypatch.setattr(iw, "_process_batch_flush", AsyncMock())
    with pytest.raises(asyncio.CancelledError):
        await iw._loop(redis)


@pytest.mark.asyncio
async def test_loop_blpop_then_cancelled(monkeypatch):
    redis = AsyncMock()
    monkeypatch.setattr(
        iw.RedisService,
        "dequeue_integration_batch_flush",
        AsyncMock(return_value=None),
    )
    redis.blpop = AsyncMock(
        side_effect=[
            (INTEGRATION_DELIVERY_QUEUE_KEY, str(uuid4()).encode()),
            asyncio.CancelledError(),
        ]
    )
    monkeypatch.setattr(iw, "_process_delivery", AsyncMock())
    with pytest.raises(asyncio.CancelledError):
        await iw._loop(redis)


@pytest.mark.asyncio
async def test_loop_exception_then_cancelled(monkeypatch):
    redis = AsyncMock()
    sleep_mock = AsyncMock()
    monkeypatch.setattr(iw.asyncio, "sleep", sleep_mock)
    monkeypatch.setattr(
        iw.RedisService,
        "dequeue_integration_batch_flush",
        AsyncMock(side_effect=[RuntimeError("boom"), asyncio.CancelledError()]),
    )
    with pytest.raises(asyncio.CancelledError):
        await iw._loop(redis)
    sleep_mock.assert_awaited()


@pytest.mark.asyncio
async def test_start_integration_worker_enabled_disabled(monkeypatch):
    redis = AsyncMock()
    monkeypatch.setattr(iw, "INTEGRATION_WORKER_ENABLED", False)
    assert await iw.start_integration_worker(redis) is None

    monkeypatch.setattr(iw, "INTEGRATION_WORKER_ENABLED", True)
    monkeypatch.setattr(iw, "_loop", AsyncMock(side_effect=asyncio.CancelledError()))
    task = await iw.start_integration_worker(redis)
    assert isinstance(task, asyncio.Task)
    with pytest.raises(asyncio.CancelledError):
        await task
