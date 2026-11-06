"""Event consumer: Kafka/Redis ingest routing, dedupe, and shutdown flush."""

from unittest.mock import AsyncMock, patch

import pytest

from app.services import event_consumer as ec


@pytest.mark.asyncio
async def test_flush_event_batch_persists_by_default():
    redis = AsyncMock()
    payloads = ['{"pipeline_id":"p","company_id":"c","event_type":"detection"}']
    batch = list(payloads)

    with patch.object(
        ec, "_try_persist_and_notify_batch", new_callable=AsyncMock
    ) as persist:
        await ec._flush_event_batch(batch, redis, persist=True)

    persist.assert_awaited_once()
    assert persist.await_args.args[0] == payloads
    assert persist.await_args.args[1] is redis
    assert batch == []


@pytest.mark.asyncio
async def test_prepare_ingest_persist_skips_when_peer_still_processing():
    redis = AsyncMock()
    redis.set = AsyncMock(return_value=False)
    redis.get = AsyncMock(return_value=ec.INGEST_STATUS_PROCESSING)

    event = {
        "ingest_id": "abc-123",
        "pipeline_id": "p",
        "company_id": "c",
        "event_type": "detection",
    }

    assert await ec._prepare_ingest_persist(redis, event) is False


@pytest.mark.asyncio
async def test_prepare_ingest_persist_claims_then_skips_when_done():
    redis = AsyncMock()
    redis.set = AsyncMock(side_effect=[True, False])
    redis.get = AsyncMock(return_value=ec.INGEST_STATUS_DONE)

    event = {
        "ingest_id": "abc-123",
        "pipeline_id": "p",
        "company_id": "c",
        "event_type": "detection",
    }

    assert await ec._prepare_ingest_persist(redis, event) is True
    assert await ec._prepare_ingest_persist(redis, event) is False
    redis.set.assert_awaited()
    assert redis.set.await_args.kwargs.get("nx") is True


@pytest.mark.asyncio
async def test_try_persist_and_notify_skips_when_dedupe_done():
    payload = (
        '{"ingest_id":"x","pipeline_id":"00000000-0000-0000-0000-000000000001",'
        '"company_id":"00000000-0000-0000-0000-000000000002","event_type":"detection"}'
    )
    redis = AsyncMock()

    with patch.object(
        ec, "_prepare_ingest_persist", new_callable=AsyncMock, return_value=False
    ):
        with patch(
            "app.services.event_service.create_event",
            new_callable=AsyncMock,
        ) as create_event:
            outcome = await ec._try_persist_and_notify(payload, redis)

    assert outcome == "ok"
    create_event.assert_not_called()


@pytest.mark.asyncio
async def test_try_persist_and_notify_releases_dedupe_on_db_failure():
    payload = (
        '{"ingest_id":"x","pipeline_id":"00000000-0000-0000-0000-000000000001",'
        '"company_id":"00000000-0000-0000-0000-000000000002","event_type":"detection"}'
    )
    redis = AsyncMock()

    with patch.object(
        ec, "_prepare_ingest_persist", new_callable=AsyncMock, return_value=True
    ):
        with patch.object(
            ec, "_release_ingest_slot", new_callable=AsyncMock
        ) as release:
            with patch(
                "app.services.event_service.create_event",
                new_callable=AsyncMock,
                side_effect=RuntimeError("db down"),
            ):
                outcome = await ec._try_persist_and_notify(payload, redis)

    assert outcome == "fail"
    release.assert_awaited_once_with(redis, "x")


@pytest.mark.asyncio
async def test_try_persist_and_notify_dlq_uses_skip_dedupe():
    payload = (
        '{"ingest_id":"x","pipeline_id":"00000000-0000-0000-0000-000000000001",'
        '"company_id":"00000000-0000-0000-0000-000000000002","event_type":"detection"}'
    )
    redis = AsyncMock()

    with patch.object(ec, "_prepare_ingest_persist", new_callable=AsyncMock) as prepare:
        with patch.object(ec, "_mark_ingest_complete", new_callable=AsyncMock):
            with patch(
                "app.services.event_service.create_event",
                new_callable=AsyncMock,
            ):
                with patch(
                    "app.services.event_consumer.notify_event", new_callable=AsyncMock
                ):
                    with patch(
                        "app.services.event_consumer.AsyncSessionLocal"
                    ) as session_cls:
                        session = AsyncMock()
                        session.__aenter__ = AsyncMock(return_value=session)
                        session.__aexit__ = AsyncMock(return_value=None)
                        session.get = AsyncMock(return_value=None)
                        session.commit = AsyncMock()
                        session_cls.return_value = session
                        prepare.return_value = False
                        outcome = await ec._try_persist_and_notify(
                            payload, redis, skip_dedupe=True
                        )

    assert outcome == "ok"
    assert prepare.await_args.kwargs.get("skip_dedupe") is True


@pytest.mark.asyncio
async def test_flush_event_batch_skips_persist_when_disabled():
    redis = AsyncMock()
    batch = ['{"pipeline_id":"p","company_id":"c","event_type":"detection"}']

    with patch.object(
        ec, "_try_persist_and_notify_batch", new_callable=AsyncMock
    ) as persist:
        await ec._flush_event_batch(batch, redis, persist=False)

    persist.assert_not_called()
    assert batch == []
