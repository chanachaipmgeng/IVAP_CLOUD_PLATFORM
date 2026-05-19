"""Event consumer: Kafka/Redis ingest routing, dedupe, and shutdown flush."""

from unittest.mock import AsyncMock, patch

import pytest

from app.services import event_consumer as ec


@pytest.mark.asyncio
async def test_flush_event_batch_skips_persist_when_disabled():
    redis = AsyncMock()
    batch = ['{"pipeline_id":"p","company_id":"c","event_type":"detection"}']

    with patch.object(ec, "_try_persist_and_notify_batch", new_callable=AsyncMock) as persist:
        await ec._flush_event_batch(batch, redis, persist=False)

    persist.assert_not_called()
    assert batch == []


@pytest.mark.asyncio
async def test_flush_event_batch_persists_when_requested(monkeypatch):
    monkeypatch.delenv("ENABLE_KAFKA_BROKER", raising=False)
    redis = AsyncMock()
    payloads = ['{"pipeline_id":"p","company_id":"c","event_type":"detection"}']
    batch = list(payloads)

    with patch.object(ec, "_try_persist_and_notify_batch", new_callable=AsyncMock) as persist:
        await ec._flush_event_batch(batch, redis, persist=True)

    persist.assert_awaited_once()
    assert persist.await_args.args[0] == payloads
    assert persist.await_args.args[1] is redis
    assert persist.await_args.kwargs.get("dedupe") is False
    assert batch == []


@pytest.mark.asyncio
async def test_flush_event_batch_uses_dedupe_when_kafka_enabled(monkeypatch):
    monkeypatch.setenv("ENABLE_KAFKA_BROKER", "1")
    redis = AsyncMock()
    batch = ['{"pipeline_id":"p","company_id":"c","event_type":"detection"}']

    with patch.object(ec, "_try_persist_and_notify_batch", new_callable=AsyncMock) as persist:
        await ec._flush_event_batch(batch, redis, persist=True)

    persist.assert_awaited_once()
    assert persist.await_args.kwargs.get("dedupe") is True


@pytest.mark.asyncio
async def test_ingest_dedupe_second_claimant_skipped():
    redis = AsyncMock()
    redis.set = AsyncMock(side_effect=[True, False])
    fp = "c:p:detection:ts:1"

    assert await ec._try_acquire_ingest_slot(redis, fp) is True
    assert await ec._try_acquire_ingest_slot(redis, fp) is False
    redis.set.assert_awaited()


def test_kafka_persists_events_follows_broker_flag(monkeypatch):
    from app.services import kafka_broker

    monkeypatch.delenv("ENABLE_KAFKA_BROKER", raising=False)
    assert ec._kafka_persists_events() is False

    monkeypatch.setenv("ENABLE_KAFKA_BROKER", "1")
    assert ec._kafka_persists_events() is True

    monkeypatch.setenv("ENABLE_KAFKA_BROKER", "0")
    assert kafka_broker.is_enabled() is False
    assert ec._kafka_persists_events() is False
