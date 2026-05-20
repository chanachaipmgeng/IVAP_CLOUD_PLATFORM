"""Event consumer: Kafka/Redis ingest routing and shutdown flush."""

from unittest.mock import AsyncMock, patch

import pytest

from app.services import event_consumer as ec


@pytest.mark.asyncio
async def test_flush_event_batch_skips_persist_when_kafka_owns_ingest():
    redis = AsyncMock()
    batch = ['{"pipeline_id":"p","company_id":"c","event_type":"detection"}']

    with patch.object(ec, "_try_persist_and_notify_batch", new_callable=AsyncMock) as persist:
        await ec._flush_event_batch(batch, redis, persist=False)

    persist.assert_not_called()
    assert batch == []


@pytest.mark.asyncio
async def test_flush_event_batch_persists_when_requested():
    redis = AsyncMock()
    payloads = ['{"pipeline_id":"p","company_id":"c","event_type":"detection"}']
    batch = list(payloads)

    with patch.object(ec, "_try_persist_and_notify_batch", new_callable=AsyncMock) as persist:
        await ec._flush_event_batch(batch, redis, persist=True)

    persist.assert_awaited_once()
    assert persist.await_args.args[0] == payloads
    assert persist.await_args.args[1] is redis
    assert batch == []


def test_kafka_persists_events_requires_active_consumer(monkeypatch):
    from app.services import kafka_broker

    monkeypatch.delenv("ENABLE_KAFKA_BROKER", raising=False)
    ec._kafka_consumer_active = False
    assert ec._kafka_persists_events() is False
    assert ec._redis_should_persist_events() is True

    monkeypatch.setenv("ENABLE_KAFKA_BROKER", "1")
    assert kafka_broker.is_enabled() is True
    assert ec._kafka_persists_events() is False
    assert ec._redis_should_persist_events() is True

    ec._kafka_consumer_active = True
    assert ec._kafka_persists_events() is True
    assert ec._redis_should_persist_events() is False

    ec._kafka_consumer_active = False
    monkeypatch.setenv("ENABLE_KAFKA_BROKER", "0")
    assert kafka_broker.is_enabled() is False
    assert ec._kafka_persists_events() is False
