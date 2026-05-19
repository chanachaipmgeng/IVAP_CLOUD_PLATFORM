import json
from contextlib import asynccontextmanager
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.models.tenant import Company
from app.models.vision import AIModel, Camera, Pipeline
from app.services import event_consumer as event_consumer_mod
from app.services.event_consumer import (
    EVENTS_DLQ_KEY,
    _claim_event_processing,
    _event_dedup_key,
    _push_dlq,
    _try_persist_and_notify,
)


def _patch_async_session_local(monkeypatch: pytest.MonkeyPatch, db_session: AsyncSession) -> None:
    """ให้ event consumer ใช้ session เดียวกับเทส (SQLite in-memory)."""

    class _SessionFactory:
        def __call__(self):
            @asynccontextmanager
            async def _cm():
                yield db_session

            return _cm()

    monkeypatch.setattr(event_consumer_mod, "AsyncSessionLocal", _SessionFactory())


@pytest.mark.asyncio
async def test_push_dlq_increases_list_length():
    redis = app.state.redis
    await redis.delete(EVENTS_DLQ_KEY)
    raw = json.dumps({"pipeline_id": str(uuid4()), "company_id": str(uuid4())})
    await _push_dlq(redis, raw, 0)
    assert await redis.llen(EVENTS_DLQ_KEY) == 1


@pytest.mark.asyncio
async def test_try_persist_and_notify_ok(
    db_session: AsyncSession,
    test_company: Company,
    monkeypatch: pytest.MonkeyPatch,
):
    _patch_async_session_local(monkeypatch, db_session)
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        location_id=None,
        name="DLQ Cam",
        stream_url="rtsp://x",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="DLQ Model",
        model_type="yolov8",
        file_path="/tmp/dlq.pt",
        version="1",
        config=None,
    )
    pipe = Pipeline(
        id=uuid4(),
        camera_id=cam.id,
        model_id=mdl.id,
        ai_config=None,
        status="stopped",
        is_active=False,
    )
    db_session.add(cam)
    db_session.add(mdl)
    db_session.add(pipe)
    await db_session.commit()

    payload = {
        "pipeline_id": str(pipe.id),
        "company_id": str(test_company.id),
        "event_type": "yolov8_detection",
        "payload": {"x": 1},
    }
    assert await _try_persist_and_notify(json.dumps(payload)) == "ok"


@pytest.mark.asyncio
async def test_try_persist_and_notify_fail_on_db(
    db_session: AsyncSession,
    test_company: Company,
    monkeypatch: pytest.MonkeyPatch,
):
    _patch_async_session_local(monkeypatch, db_session)

    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        location_id=None,
        name="DLQ Cam 2",
        stream_url="rtsp://y",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="DLQ Model 2",
        model_type="yolov8",
        file_path="/tmp/dlq2.pt",
        version="1",
        config=None,
    )
    pipe = Pipeline(
        id=uuid4(),
        camera_id=cam.id,
        model_id=mdl.id,
        ai_config=None,
        status="stopped",
        is_active=False,
    )
    db_session.add(cam)
    db_session.add(mdl)
    db_session.add(pipe)
    await db_session.commit()

    async def boom(*_a, **_k):
        raise RuntimeError("simulated DB failure")

    monkeypatch.setattr(event_consumer_mod, "create_event", boom)

    payload = {
        "pipeline_id": str(pipe.id),
        "company_id": str(test_company.id),
        "event_type": "yolov8_detection",
    }
    assert await _try_persist_and_notify(json.dumps(payload)) == "fail"


@pytest.mark.asyncio
async def test_event_dedup_key_stable_for_worker_payload():
    payload = {
        "pipeline_id": "p1",
        "company_id": "c1",
        "event_type": "smoke_alarm",
        "timestamp": "2026-05-19T10:00:00+00:00",
        "payload": {"frame_number": 42},
        "snapshot_url": "/snapshots/x.jpg",
    }
    k1 = _event_dedup_key(payload)
    k2 = _event_dedup_key(dict(payload))
    assert k1 is not None and k1 == k2


@pytest.mark.asyncio
async def test_claim_event_processing_dedupes_duplicate_delivery():
    redis = app.state.redis
    event = {
        "pipeline_id": str(uuid4()),
        "company_id": str(uuid4()),
        "event_type": "yolov8_detection",
        "timestamp": "2026-05-19T10:00:01+00:00",
        "payload": {"frame_number": 7},
    }
    key = _event_dedup_key(event)
    assert key is not None
    await redis.delete(key)
    assert await _claim_event_processing(redis, event) is True
    assert await _claim_event_processing(redis, event) is False
