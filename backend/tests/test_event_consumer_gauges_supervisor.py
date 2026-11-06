"""AsyncMock coverage for event_consumer gauges, wait loop, supervisor, Kafka path."""

from __future__ import annotations

import asyncio
import sys
import types
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services import event_consumer as ec


def _mock_counter():
    inc = MagicMock()
    labels_ret = MagicMock()
    labels_ret.inc = inc
    counter = MagicMock()
    counter.labels = MagicMock(return_value=labels_ret)
    return counter, inc, labels_ret


@pytest.mark.asyncio
async def test_refresh_stream_gauges_xlen_ok(monkeypatch):
    redis = AsyncMock()
    redis.xlen = AsyncMock(return_value=99)
    redis.xpending = AsyncMock(return_value=(5, b"a", b"b", 1))
    set_len = MagicMock()
    set_pend = MagicMock()
    monkeypatch.setattr(ec.events_stream_length, "set", set_len)
    monkeypatch.setattr(ec.events_stream_pending, "set", set_pend)
    await ec._refresh_stream_gauges(redis)
    set_len.assert_called_once_with(99.0)
    set_pend.assert_called_once_with(5.0)


@pytest.mark.asyncio
async def test_refresh_stream_gauges_xlen_error(monkeypatch):
    redis = AsyncMock()
    redis.xlen = AsyncMock(side_effect=RuntimeError("xlen down"))
    redis.xpending = AsyncMock(return_value=[2, b"0", b"0"])
    set_len = MagicMock()
    set_pend = MagicMock()
    monkeypatch.setattr(ec.events_stream_length, "set", set_len)
    monkeypatch.setattr(ec.events_stream_pending, "set", set_pend)
    await ec._refresh_stream_gauges(redis)
    set_len.assert_not_called()
    set_pend.assert_called_once_with(2.0)


@pytest.mark.asyncio
async def test_refresh_stream_gauges_xpending_dict_and_error(monkeypatch):
    redis = AsyncMock()
    redis.xlen = AsyncMock(return_value=0)
    redis.xpending = AsyncMock(return_value={"pending": "9"})
    set_pend = MagicMock()
    monkeypatch.setattr(ec.events_stream_length, "set", MagicMock())
    monkeypatch.setattr(ec.events_stream_pending, "set", set_pend)
    await ec._refresh_stream_gauges(redis)
    set_pend.assert_called_once_with(9.0)

    set_pend.reset_mock()
    redis.xpending = AsyncMock(side_effect=RuntimeError("xp fail"))
    await ec._refresh_stream_gauges(redis)
    set_pend.assert_not_called()


@pytest.mark.asyncio
async def test_wait_for_redis_fail_then_succeed(monkeypatch):
    redis = AsyncMock()
    redis.ping = AsyncMock(side_effect=[ConnectionError("down"), None])
    sleep_mock = AsyncMock()
    monkeypatch.setattr(ec.asyncio, "sleep", sleep_mock)
    await ec._wait_for_redis(redis, label="t")
    assert sleep_mock.await_count == 1
    assert redis.ping.await_count == 2


@pytest.mark.asyncio
async def test_wait_for_redis_cancelled(monkeypatch):
    redis = AsyncMock()
    redis.ping = AsyncMock(side_effect=asyncio.CancelledError())
    with pytest.raises(asyncio.CancelledError):
        await ec._wait_for_redis(redis, label="t")


@pytest.mark.asyncio
async def test_run_supervised_consumer_run_returns_cancellable(monkeypatch):
    redis = AsyncMock()
    redis.ping = AsyncMock(return_value=True)
    counter, inc_mock, _ = _mock_counter()
    monkeypatch.setattr(ec, "consumer_restarts_total", counter)

    async def run():
        return None

    sleep_calls = 0

    async def sleep_side(delay):
        nonlocal sleep_calls
        sleep_calls += 1
        if sleep_calls >= 1:
            raise asyncio.CancelledError()
        return None

    monkeypatch.setattr(ec.asyncio, "sleep", sleep_side)

    with pytest.raises(asyncio.CancelledError):
        await ec._run_supervised_consumer("evt", run, redis)

    assert inc_mock.call_count >= 1


@pytest.mark.asyncio
async def test_run_supervised_consumer_run_raises_then_ok(monkeypatch):
    redis = AsyncMock()
    redis.ping = AsyncMock(return_value=True)
    counter, inc_mock, _ = _mock_counter()
    monkeypatch.setattr(ec, "consumer_restarts_total", counter)

    phase = {"n": 0}

    async def run():
        phase["n"] += 1
        if phase["n"] == 1:
            raise RuntimeError("first crash")
        return None

    sleep_calls = 0

    async def sleep_limited(delay):
        nonlocal sleep_calls
        sleep_calls += 1
        if sleep_calls >= 2:
            raise asyncio.CancelledError()
        return None

    monkeypatch.setattr(ec.asyncio, "sleep", sleep_limited)

    with pytest.raises(asyncio.CancelledError):
        await ec._run_supervised_consumer("evt", run, redis)

    assert phase["n"] == 2
    assert inc_mock.call_count >= 2


@pytest.mark.asyncio
async def test_consume_events_kafka_disabled(monkeypatch):
    from app.services import kafka_broker

    monkeypatch.setattr(kafka_broker, "is_enabled", lambda: False)
    await ec.consume_events_kafka()


@pytest.mark.asyncio
async def test_consume_events_kafka_import_error(monkeypatch):
    from app.services import kafka_broker

    monkeypatch.setattr(kafka_broker, "is_enabled", lambda: True)
    real_aiokafka = sys.modules.pop("aiokafka", None)
    sys.modules["aiokafka"] = types.ModuleType("aiokafka")
    try:
        await ec.consume_events_kafka()
    finally:
        if real_aiokafka is not None:
            sys.modules["aiokafka"] = real_aiokafka
        else:
            sys.modules.pop("aiokafka", None)


@pytest.mark.asyncio
async def test_consume_events_kafka_start_failed(monkeypatch):
    from app.services import kafka_broker

    monkeypatch.setattr(kafka_broker, "is_enabled", lambda: True)

    class _BadConsumer:
        def __init__(self, *a, **k):
            pass

        async def start(self):
            raise RuntimeError("no brokers")

    with patch.dict(
        sys.modules, {"aiokafka": types.SimpleNamespace(AIOKafkaConsumer=_BadConsumer)}
    ):
        await ec.consume_events_kafka()


@pytest.mark.asyncio
async def test_start_event_background_tasks_kafka_branches(monkeypatch):
    from app.services import kafka_broker

    monkeypatch.setattr(kafka_broker, "is_enabled", lambda: False)
    assert await ec.start_event_background_tasks_kafka() is None

    monkeypatch.setattr(kafka_broker, "is_enabled", lambda: True)

    async def _noop():
        return None

    monkeypatch.setattr(ec, "consume_events_kafka", _noop)
    task = await ec.start_event_background_tasks_kafka()
    assert isinstance(task, asyncio.Task)
    await task


@pytest.mark.asyncio
async def test_flush_event_batch_empty_noop():
    redis = AsyncMock()
    await ec._flush_event_batch([], redis, persist=True)
    redis.assert_not_called()


@pytest.mark.asyncio
async def test_consume_events_kafka_decode_failure_then_cancel(monkeypatch):
    """One bad message logs and continues; cancel ends consumer.stop path."""

    from app.services import kafka_broker

    monkeypatch.setattr(kafka_broker, "is_enabled", lambda: True)

    async def _noop_flush(payload_strs, redis_client_local):
        payload_strs.clear()

    monkeypatch.setattr(ec, "_try_persist_and_notify_batch", _noop_flush)

    class _Msg:
        value = object()

    class _Consumer:
        def __init__(self, *a, **k):
            self._first = True

        async def start(self):
            return None

        async def stop(self):
            return None

        async def commit(self):
            return None

        def __aiter__(self):
            return self

        async def __anext__(self):
            if self._first:
                self._first = False
                return _Msg()
            raise asyncio.CancelledError()

    with patch.dict(
        sys.modules, {"aiokafka": types.SimpleNamespace(AIOKafkaConsumer=_Consumer)}
    ):
        # consume_events_kafka catches CancelledError internally (flush + stop, no re-raise).
        await ec.consume_events_kafka()
