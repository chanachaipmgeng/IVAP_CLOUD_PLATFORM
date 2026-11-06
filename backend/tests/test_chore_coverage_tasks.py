"""Coverage: silent_failure_detector, export_worker (mocked DB/Redis)."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.models.event import Event
from app.models.governance import DataExportJob
from app.models.tenant import Company
from app.models.vision import AIModel, Camera, Pipeline
from app.tasks import export_worker, silent_failure_detector


def _test_session_local():
    try:
        from tests.conftest import TestSessionLocal as _T
    except ImportError:  # pragma: no cover
        import importlib.util
        from pathlib import Path

        path = Path(__file__).resolve().parent / "conftest.py"
        spec = importlib.util.spec_from_file_location("_ivap_conftest", path)
        mod = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(mod)
        _T = mod.TestSessionLocal
    return _T


TestSessionLocal = _test_session_local()


def _patch_silent_failure_datetime_for_sqlite(monkeypatch):
    """SQLite returns naive timestamps; align cutoff ``now(UTC)`` to naive UTC."""

    class _DateTime:
        UTC = UTC

        @staticmethod
        def now(tz=None):
            if tz is not None:
                return datetime.utcnow()
            return datetime.now()

    monkeypatch.setattr(silent_failure_detector, "datetime", _DateTime)


@pytest.mark.asyncio
async def test_silent_failure_detector_creates_alert_and_publishes(monkeypatch):
    _patch_silent_failure_datetime_for_sqlite(monkeypatch)
    monkeypatch.setattr(
        silent_failure_detector,
        "PIPELINE_HEARTBEAT_PREFIX",
        "pytest_hb:",
    )
    monkeypatch.setattr(silent_failure_detector, "SILENT_FAILURE_THRESHOLD_HOURS", 1)

    async with TestSessionLocal() as db:
        company = Company(
            id=uuid4(),
            name="SF Co",
            slug=f"sf-{uuid4().hex[:8]}",
            description="t",
        )
        db.add(company)
        await db.flush()
        cam = Camera(
            id=uuid4(),
            company_id=company.id,
            name="Cam",
            stream_url="rtsp://z",
            protocol="rtsp",
            is_active=True,
        )
        db.add(cam)
        model = AIModel(
            id=uuid4(),
            company_id=company.id,
            name="m",
            model_type="yolo",
            is_active=True,
        )
        db.add(model)
        await db.flush()
        pipe = Pipeline(
            id=uuid4(),
            company_id=company.id,
            camera_id=cam.id,
            model_id=model.id,
            is_active=True,
            status="running",
        )
        pipe.created_at = datetime.now(UTC) - timedelta(days=2)
        db.add(pipe)
        await db.commit()
        pid = pipe.id
        company_id = company.id

    class _Redis:
        def __init__(self):
            self._pub: list[tuple[str, str]] = []

        async def get(self, key: str):
            if key == f"pytest_hb:{pid}":
                return b"1"
            return None

        async def publish(self, channel: str, message: str):
            self._pub.append((channel, message))
            return 1

    redis = _Redis()

    monkeypatch.setattr("app.db.session.AsyncSessionLocal", TestSessionLocal)

    await silent_failure_detector._detect_once(redis)

    async with TestSessionLocal() as db:
        from app.models.drift_alert import ALERT_SILENT_FAILURE, ModelDriftAlert

        row = (
            await db.execute(
                select(ModelDriftAlert).where(ModelDriftAlert.pipeline_id == pid)
            )
        ).scalar_one_or_none()
        assert row is not None
        assert row.alert_type == ALERT_SILENT_FAILURE

    assert redis._pub, "expected WS publish"
    payload = json.loads(redis._pub[0][1])
    assert payload["event_type"] == "MODEL_HEALTH_DEGRADED"
    assert payload["pipeline_id"] == str(pid)
    assert payload["company_id"] == str(company_id)


@pytest.mark.asyncio
async def test_silent_failure_detector_publish_failure_only_logs(monkeypatch):
    _patch_silent_failure_datetime_for_sqlite(monkeypatch)
    monkeypatch.setattr(
        silent_failure_detector,
        "PIPELINE_HEARTBEAT_PREFIX",
        "pytest_hb2:",
    )
    monkeypatch.setattr(silent_failure_detector, "SILENT_FAILURE_THRESHOLD_HOURS", 1)

    async with TestSessionLocal() as db:
        company = Company(
            id=uuid4(),
            name="SF2",
            slug=f"sf2-{uuid4().hex[:8]}",
            description="t",
        )
        db.add(company)
        await db.flush()
        cam = Camera(
            id=uuid4(),
            company_id=company.id,
            name="Cam2",
            stream_url="rtsp://z",
            protocol="rtsp",
            is_active=True,
        )
        db.add(cam)
        model = AIModel(
            id=uuid4(),
            company_id=company.id,
            name="m2",
            model_type="yolo",
            is_active=True,
        )
        db.add(model)
        await db.flush()
        pipe = Pipeline(
            id=uuid4(),
            company_id=company.id,
            camera_id=cam.id,
            model_id=model.id,
            is_active=True,
            status="running",
        )
        pipe.created_at = datetime.now(UTC) - timedelta(days=2)
        db.add(pipe)
        await db.commit()
        pid = pipe.id

    class _Redis:
        async def get(self, key: str):
            if key == f"pytest_hb2:{pid}":
                return b"1"
            return None

        async def publish(self, _channel, _message):
            raise RuntimeError("pub down")

    monkeypatch.setattr("app.db.session.AsyncSessionLocal", TestSessionLocal)

    await silent_failure_detector._detect_once(_Redis())


@pytest.mark.asyncio
async def test_silent_failure_skips_when_no_heartbeat(monkeypatch):
    from app.tasks import silent_failure_detector as sfd

    async with TestSessionLocal() as db:
        company = Company(
            id=uuid4(),
            name="SF3",
            slug=f"sf3-{uuid4().hex[:8]}",
            description="t",
        )
        db.add(company)
        await db.flush()
        cam = Camera(
            id=uuid4(),
            company_id=company.id,
            name="Cam3",
            stream_url="rtsp://z",
            protocol="rtsp",
            is_active=True,
        )
        db.add(cam)
        model = AIModel(
            id=uuid4(),
            company_id=company.id,
            name="m3",
            model_type="yolo",
            is_active=True,
        )
        db.add(model)
        await db.flush()
        pipe = Pipeline(
            id=uuid4(),
            company_id=company.id,
            camera_id=cam.id,
            model_id=model.id,
            is_active=True,
            status="running",
        )
        db.add(pipe)
        await db.commit()
        pid = pipe.id

    class _Redis:
        async def get(self, _key):
            return None

    monkeypatch.setattr("app.db.session.AsyncSessionLocal", TestSessionLocal)
    await sfd._detect_once(_Redis())

    async with TestSessionLocal() as db:
        from app.models.drift_alert import ModelDriftAlert

        n = (
            await db.execute(
                select(ModelDriftAlert).where(ModelDriftAlert.pipeline_id == pid)
            )
        ).scalar_one_or_none()
        assert n is None


@pytest.mark.asyncio
async def test_silent_failure_skips_when_recent_event(monkeypatch):
    _patch_silent_failure_datetime_for_sqlite(monkeypatch)
    monkeypatch.setattr(
        silent_failure_detector,
        "PIPELINE_HEARTBEAT_PREFIX",
        "pytest_hb3:",
    )

    async with TestSessionLocal() as db:
        company = Company(
            id=uuid4(),
            name="SF4",
            slug=f"sf4-{uuid4().hex[:8]}",
            description="t",
        )
        db.add(company)
        await db.flush()
        cam = Camera(
            id=uuid4(),
            company_id=company.id,
            name="Cam4",
            stream_url="rtsp://z",
            protocol="rtsp",
            is_active=True,
        )
        db.add(cam)
        model = AIModel(
            id=uuid4(),
            company_id=company.id,
            name="m4",
            model_type="yolo",
            is_active=True,
        )
        db.add(model)
        await db.flush()
        pipe = Pipeline(
            id=uuid4(),
            company_id=company.id,
            camera_id=cam.id,
            model_id=model.id,
            is_active=True,
            status="running",
        )
        db.add(pipe)
        await db.flush()
        db.add(
            Event(
                id=uuid4(),
                pipeline_id=pipe.id,
                camera_id=cam.id,
                company_id=company.id,
                event_type="test",
                payload={},
                status="pending",
                created_at=datetime.utcnow(),
            )
        )
        await db.commit()
        pid = pipe.id

    class _Redis:
        async def get(self, key: str):
            if key == f"pytest_hb3:{pid}":
                return b"1"
            return None

        async def publish(self, *_a, **_k):
            raise AssertionError("should not publish")

    monkeypatch.setattr("app.db.session.AsyncSessionLocal", TestSessionLocal)
    await silent_failure_detector._detect_once(_Redis())


@pytest.mark.asyncio
async def test_export_worker_process_job_happy_path(monkeypatch):
    async with TestSessionLocal() as db:
        company = Company(
            id=uuid4(),
            name="Ex Co",
            slug=f"ex-{uuid4().hex[:8]}",
            description="t",
        )
        db.add(company)
        await db.flush()
        job = DataExportJob(
            id=uuid4(),
            company_id=company.id,
            export_type="gdpr",
            status="pending",
        )
        db.add(job)
        await db.commit()
        job_id = job.id

    monkeypatch.setattr("app.db.session.AsyncSessionLocal", TestSessionLocal)
    monkeypatch.setattr(
        export_worker, "run_export_job", AsyncMock(return_value="/tmp/out.zip")
    )

    await export_worker._process_job(str(job_id))

    async with TestSessionLocal() as db:
        refreshed = await db.get(DataExportJob, job_id)
        assert refreshed is not None
        assert refreshed.status == "completed"
        assert refreshed.file_path == "/tmp/out.zip"


@pytest.mark.asyncio
async def test_export_worker_invalid_job_id():
    await export_worker._process_job("not-a-uuid")


@pytest.mark.asyncio
async def test_export_worker_job_missing(monkeypatch):
    monkeypatch.setattr("app.db.session.AsyncSessionLocal", TestSessionLocal)
    await export_worker._process_job(str(uuid4()))


@pytest.mark.asyncio
async def test_export_worker_skips_wrong_status(monkeypatch):
    async with TestSessionLocal() as db:
        company = Company(
            id=uuid4(),
            name="Ex2",
            slug=f"ex2-{uuid4().hex[:8]}",
            description="t",
        )
        db.add(company)
        await db.flush()
        job = DataExportJob(
            id=uuid4(),
            company_id=company.id,
            export_type="gdpr",
            status="completed",
        )
        db.add(job)
        await db.commit()
        jid = job.id

    monkeypatch.setattr("app.db.session.AsyncSessionLocal", TestSessionLocal)
    mock_run = AsyncMock()
    monkeypatch.setattr(export_worker, "run_export_job", mock_run)

    await export_worker._process_job(str(jid))
    mock_run.assert_not_called()


@pytest.mark.asyncio
async def test_export_worker_marks_failed_when_runner_raises(monkeypatch):
    async with TestSessionLocal() as db:
        company = Company(
            id=uuid4(),
            name="Ex3",
            slug=f"ex3-{uuid4().hex[:8]}",
            description="t",
        )
        db.add(company)
        await db.flush()
        job = DataExportJob(
            id=uuid4(),
            company_id=company.id,
            export_type="gdpr",
            status="pending",
        )
        db.add(job)
        await db.commit()
        jid = job.id

    monkeypatch.setattr("app.db.session.AsyncSessionLocal", TestSessionLocal)
    monkeypatch.setattr(
        export_worker, "run_export_job", AsyncMock(side_effect=ValueError("boom"))
    )

    await export_worker._process_job(str(jid))

    async with TestSessionLocal() as db:
        refreshed = await db.get(DataExportJob, jid)
        assert refreshed is not None
        assert refreshed.status == "failed"
        assert "boom" in (refreshed.error_message or "")


@pytest.mark.asyncio
async def test_start_silent_failure_returns_none_when_disabled(monkeypatch):
    monkeypatch.setattr(silent_failure_detector, "SILENT_FAILURE_ENABLED", False)
    assert (
        await silent_failure_detector.start_silent_failure_detector(MagicMock()) is None
    )


@pytest.mark.asyncio
async def test_start_export_worker_disabled(monkeypatch):
    monkeypatch.setattr(export_worker, "EXPORT_WORKER_ENABLED", False)
    assert await export_worker.start_export_worker(MagicMock()) is None


@pytest.mark.asyncio
async def test_start_export_worker_returns_named_task(monkeypatch):
    redis = MagicMock()
    redis.blpop = AsyncMock(side_effect=asyncio.CancelledError())

    monkeypatch.setattr(export_worker, "EXPORT_WORKER_ENABLED", True)
    t = await export_worker.start_export_worker(redis)
    assert t is not None
    assert t.get_name() == "export_worker"
    t.cancel()
    with pytest.raises(asyncio.CancelledError):
        await t
