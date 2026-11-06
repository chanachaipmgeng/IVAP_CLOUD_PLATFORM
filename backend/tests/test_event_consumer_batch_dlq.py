"""event_consumer batch path — invalid payloads → DLQ (no DB persist)."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.services import event_consumer as ec


@pytest.mark.asyncio
async def test_try_persist_and_notify_batch_invalid_json_to_dlq():
    redis = AsyncMock()
    redis.lpush = AsyncMock()
    await ec._try_persist_and_notify_batch(["not-json", "{}"], redis)
    # empty events (missing ids) + invalid json → DLQ for failed parse only;
    # missing pipeline/company are skipped silently without DLQ
    assert redis.lpush.await_count >= 1


@pytest.mark.asyncio
async def test_try_persist_and_notify_batch_skips_pipeline_events(monkeypatch):
    redis = AsyncMock()
    redis.lpush = AsyncMock()
    monkeypatch.setattr(ec, "_prepare_ingest_persist", AsyncMock(return_value=True))
    payload = json.dumps(
        {
            "pipeline_id": str(uuid4()),
            "company_id": str(uuid4()),
            "event_type": "PIPELINE_STARTED",
        }
    )
    await ec._try_persist_and_notify_batch([payload], redis)
    redis.lpush.assert_not_called()


@pytest.mark.asyncio
async def test_flush_event_batch_persist_false_clears():
    redis = AsyncMock()
    batch = ["a", "b"]
    await ec._flush_event_batch(batch, redis, persist=False)
    assert batch == []


@pytest.mark.asyncio
async def test_flush_event_batch_empty_noop():
    redis = AsyncMock()
    await ec._flush_event_batch([], redis, persist=True)
