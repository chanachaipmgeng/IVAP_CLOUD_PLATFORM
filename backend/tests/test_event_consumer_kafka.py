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


def test_kafka_persists_events_follows_broker_flag(monkeypatch):
    from app.services import kafka_broker

    monkeypatch.delenv("ENABLE_KAFKA_BROKER", raising=False)
    assert ec._kafka_persists_events() is False

    monkeypatch.setenv("ENABLE_KAFKA_BROKER", "1")
    assert ec._kafka_persists_events() is True

    monkeypatch.setenv("ENABLE_KAFKA_BROKER", "0")
    assert kafka_broker.is_enabled() is False
    assert ec._kafka_persists_events() is False


def test_redis_persist_fallback_when_kafka_consumer_not_ingesting(monkeypatch):
    monkeypatch.setenv("ENABLE_KAFKA_BROKER", "1")
    ec._kafka_consumer_ingesting = False
    try:
        assert ec._kafka_owns_durable_ingest() is False
        assert ec._redis_should_persist() is True
    finally:
        ec._kafka_consumer_ingesting = False


def test_redis_skips_persist_when_kafka_consumer_is_ingesting(monkeypatch):
    monkeypatch.setenv("ENABLE_KAFKA_BROKER", "1")
    ec._kafka_consumer_ingesting = True
    try:
        assert ec._kafka_owns_durable_ingest() is True
        assert ec._redis_should_persist() is False
    finally:
        ec._kafka_consumer_ingesting = False


@pytest.mark.asyncio
async def test_flush_event_batch_persists_from_redis_when_kafka_not_ingesting(monkeypatch):
    monkeypatch.setenv("ENABLE_KAFKA_BROKER", "1")
    ec._kafka_consumer_ingesting = False
    redis = AsyncMock()
    batch = ['{"pipeline_id":"p","company_id":"c","event_type":"detection"}']

    try:
        with patch.object(ec, "_try_persist_and_notify_batch", new_callable=AsyncMock) as persist:
            await ec._flush_event_batch(batch, redis, persist=ec._redis_should_persist())

        persist.assert_awaited_once()
        assert batch == []
    finally:
        ec._kafka_consumer_ingesting = False
