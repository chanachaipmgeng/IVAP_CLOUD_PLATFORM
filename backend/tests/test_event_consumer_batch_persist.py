"""Bulk persist success/failure paths for event_consumer (heavily mocked)."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.services import event_consumer as ec


@pytest.mark.asyncio
async def test_batch_persist_success(monkeypatch):
    pipe_id = uuid4()
    company_id = uuid4()
    payload = json.dumps(
        {
            "pipeline_id": str(pipe_id),
            "company_id": str(company_id),
            "event_type": "detection",
            "ingest_id": "ing-1",
            "confidence": 0.9,
            "payload": {},
        }
    )
    redis = AsyncMock()
    monkeypatch.setattr(ec, "_prepare_ingest_persist", AsyncMock(return_value=True))
    monkeypatch.setattr(ec, "_mark_ingest_complete", AsyncMock())
    monkeypatch.setattr(ec, "notify_event", AsyncMock())
    monkeypatch.setattr(ec, "schedule_deliveries_for_event", AsyncMock(return_value=[]))
    monkeypatch.setattr(ec, "enqueue_scheduled_deliveries", AsyncMock())
    monkeypatch.setattr(ec, "_observe_e2e_latency", MagicMock())

    pipe = SimpleNamespace(
        id=pipe_id,
        ai_config={"notify": {"enabled": True}},
        active_ai_model_version_id=None,
    )
    saved = SimpleNamespace(id=uuid4())

    db = AsyncMock()
    result = MagicMock()
    result.scalars.return_value.all.return_value = [pipe]
    db.execute = AsyncMock(return_value=result)
    db.commit = AsyncMock()
    db.rollback = AsyncMock()

    class _Factory:
        def __call__(self):
            @asynccontextmanager
            async def _cm():
                yield db

            return _cm()

    monkeypatch.setattr(ec, "AsyncSessionLocal", _Factory())

    async def _bulk(db_arg, creates):
        return [saved]

    monkeypatch.setattr(
        "app.services.event_service.create_events_bulk",
        _bulk,
    )

    await ec._try_persist_and_notify_batch([payload], redis)
    ec._mark_ingest_complete.assert_awaited()
    ec.notify_event.assert_awaited()


@pytest.mark.asyncio
async def test_batch_persist_db_failure_dlq(monkeypatch):
    pipe_id = uuid4()
    company_id = uuid4()
    payload = json.dumps(
        {
            "pipeline_id": str(pipe_id),
            "company_id": str(company_id),
            "event_type": "detection",
            "ingest_id": "ing-2",
        }
    )
    redis = AsyncMock()
    redis.lpush = AsyncMock()
    monkeypatch.setattr(ec, "_prepare_ingest_persist", AsyncMock(return_value=True))
    monkeypatch.setattr(ec, "_release_ingest_slot", AsyncMock())
    monkeypatch.setattr(ec, "_push_dlq", AsyncMock())

    db = AsyncMock()
    db.execute = AsyncMock(side_effect=RuntimeError("db boom"))
    db.rollback = AsyncMock()

    class _Factory:
        def __call__(self):
            @asynccontextmanager
            async def _cm():
                yield db

            return _cm()

    monkeypatch.setattr(ec, "AsyncSessionLocal", _Factory())
    await ec._try_persist_and_notify_batch([payload], redis)
    ec._push_dlq.assert_awaited()
    ec._release_ingest_slot.assert_awaited()
