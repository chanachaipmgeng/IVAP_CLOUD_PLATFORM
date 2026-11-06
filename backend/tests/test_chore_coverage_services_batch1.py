"""Targeted coverage: camera_health, worker_node, auth_public (mocked)."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import Request
from sqlalchemy import select

from app.models.governance import WorkerNode
from app.models.tenant import Company
from app.models.user import User, UserRole
from app.models.vision import Camera
from app.schemas.auth_public_schema import AccessRequestBody, ForgotPasswordBody
from app.services import auth_public_service, camera_health_service, worker_node_service


def _load_test_session_local():
    """Reuse session factory from tests/conftest (same in-memory DB as fixtures)."""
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


TestSessionLocal = _load_test_session_local()


@pytest.mark.asyncio
async def test_get_camera_health_heatmap_joins_camera_name(monkeypatch):
    bucket = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    monkeypatch.setattr(camera_health_service, "_current_bucket", lambda: bucket)

    async with TestSessionLocal() as db:
        company = Company(
            id=uuid4(),
            name="Cam Co",
            slug=f"cam-co-{uuid4().hex[:8]}",
            description="t",
        )
        db.add(company)
        await db.flush()
        cam = Camera(
            id=uuid4(),
            company_id=company.id,
            name="Line A",
            stream_url="rtsp://x",
            protocol="rtsp",
            is_active=True,
        )
        db.add(cam)
        from app.models.camera_health import CameraHealthScore

        db.add(
            CameraHealthScore(
                camera_id=cam.id,
                company_id=company.id,
                bucket_ts=bucket,
                avg_fps=5.0,
                avg_confidence=0.9,
                blur_score=1.0,
                brightness=100.0,
                frame_count=1,
                event_count=0,
            )
        )
        await db.commit()

        rows = await camera_health_service.get_camera_health_heatmap(
            db, company_id=company.id, hours=48
        )
        assert len(rows) == 1
        assert rows[0]["camera_id"] == str(cam.id)
        assert rows[0]["name"] == "Line A"


@pytest.mark.asyncio
async def test_sync_worker_nodes_from_redis_inserts_and_updates():
    key = "ai_vision:worker_heartbeat:w-1"
    payload = '{"worker_id":"w-1","hostname":"h1","worker_type":"inference","extra":1}'

    class _Redis:
        async def scan_iter(self, match: str):
            assert "worker_heartbeat" in match
            yield key

        async def get(self, k):
            assert k == key
            return payload.encode()

    redis = _Redis()

    async with TestSessionLocal() as db:
        synced = await worker_node_service.sync_worker_nodes_from_redis(db, redis)
        assert len(synced) == 1
        assert synced[0].worker_id == "w-1"
        assert synced[0].metadata_ is not None
        await db.commit()

    payload2 = '{"worker_id":"w-1","hostname":"h2","worker_type":"inference"}'

    class _Redis2(_Redis):
        async def get(self, k):
            return payload2.encode()

    async with TestSessionLocal() as db:
        await worker_node_service.sync_worker_nodes_from_redis(db, _Redis2())
        row = (
            await db.execute(select(WorkerNode).where(WorkerNode.worker_id == "w-1"))
        ).scalar_one()
        assert row.hostname == "h2"


@pytest.mark.asyncio
async def test_submit_access_request_audits_and_returns_message(monkeypatch):
    mock_log = AsyncMock()
    monkeypatch.setattr(auth_public_service.audit_service, "log_action", mock_log)

    req = Request(
        {
            "type": "http",
            "headers": [
                (b"x-forwarded-for", b"203.0.113.5, 10.0.0.1"),
                (b"user-agent", b"pytest"),
            ],
            "client": ("127.0.0.1", 1234),
            "server": ("test", 80),
        }
    )
    body = AccessRequestBody(
        email="req@example.com",
        full_name="Pat Requester",
        company_name="Acme",
        phone=None,
        message=None,
    )

    async with TestSessionLocal() as db:
        out = await auth_public_service.submit_access_request(db, body, req)
    assert "received" in out["message"]
    mock_log.assert_awaited_once()
    kwargs = mock_log.await_args.kwargs
    assert kwargs["action"] == "access_request"
    assert kwargs["ip_address"] == "203.0.113.5"


@pytest.mark.asyncio
async def test_submit_forgot_password_active_user_triggers_email_paths(monkeypatch):
    mock_log = AsyncMock()
    monkeypatch.setattr(auth_public_service.audit_service, "log_action", mock_log)

    mock_provider = AsyncMock()
    monkeypatch.setattr(
        "app.services.notification_providers.EmailProvider",
        lambda *a, **k: mock_provider,
    )

    fake = SimpleNamespace(
        SMTP_HOST="smtp.example.com",
        SMTP_PORT=587,
        SMTP_USER="u",
        SMTP_PASSWORD="p",
        SMTP_FROM="admin@ivap.test",
    )
    monkeypatch.setattr(auth_public_service, "get_settings", lambda: fake)

    async with TestSessionLocal() as db:
        company = Company(
            id=uuid4(),
            name="U Co",
            slug=f"u-co-{uuid4().hex[:8]}",
            description="t",
        )
        db.add(company)
        await db.flush()
        user = User(
            id=uuid4(),
            email="active@example.com",
            hashed_password="x",
            full_name="Active User",
            role=UserRole.USER.value,
            company_id=company.id,
            is_active=True,
        )
        db.add(user)
        await db.commit()

        req = Request(
            {
                "type": "http",
                "headers": [],
                "client": ("10.0.0.2", 80),
                "server": ("test", 80),
            }
        )
        body = ForgotPasswordBody(email="active@example.com")
        await auth_public_service.submit_forgot_password(db, body, req)

    assert mock_provider.send.await_count == 2


@pytest.mark.asyncio
async def test_maybe_notify_platform_swallows_email_failure(monkeypatch):
    mock_provider = AsyncMock(side_effect=RuntimeError("smtp down"))
    monkeypatch.setattr(
        "app.services.notification_providers.EmailProvider",
        lambda *a, **k: mock_provider,
    )
    fake = SimpleNamespace(
        SMTP_HOST="smtp.example.com",
        SMTP_PORT=587,
        SMTP_USER="u",
        SMTP_PASSWORD="p",
        SMTP_FROM="admin@ivap.test",
    )
    monkeypatch.setattr(auth_public_service, "get_settings", lambda: fake)

    await auth_public_service._maybe_notify_platform(subject="S", body="B")
    mock_provider.send.assert_awaited_once()


def test_compute_blur_and_brightness_none_image():
    assert camera_health_service.compute_blur_score(None) is None
    assert camera_health_service.compute_brightness(None) is None


@pytest.mark.asyncio
async def test_upsert_camera_health_twice_accumulates_counts(monkeypatch):
    bucket = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    monkeypatch.setattr(camera_health_service, "_current_bucket", lambda: bucket)

    async with TestSessionLocal() as db:
        company = Company(
            id=uuid4(),
            name="H Co",
            slug=f"h-co-{uuid4().hex[:8]}",
            description="t",
        )
        db.add(company)
        await db.flush()
        cam = Camera(
            id=uuid4(),
            company_id=company.id,
            name="C1",
            stream_url="rtsp://y",
            protocol="rtsp",
            is_active=True,
        )
        db.add(cam)
        await db.commit()

        await camera_health_service.upsert_camera_health(
            db,
            camera_id=cam.id,
            company_id=company.id,
            avg_fps=10.0,
            frames_observed=3,
            events_observed=1,
        )
        await db.commit()
        await camera_health_service.upsert_camera_health(
            db,
            camera_id=cam.id,
            company_id=company.id,
            avg_fps=20.0,
            frames_observed=2,
            events_observed=4,
        )
        await db.commit()

        from app.models.camera_health import CameraHealthScore

        row = (
            await db.execute(
                select(CameraHealthScore).where(CameraHealthScore.camera_id == cam.id)
            )
        ).scalar_one()
        assert row.frame_count == 5
        assert row.event_count == 5
        assert row.avg_fps == 20.0


@pytest.mark.asyncio
async def test_maybe_email_user_skips_when_smtp_not_ready(monkeypatch):
    monkeypatch.setattr(auth_public_service, "_smtp_ready", lambda: False)
    await auth_public_service._maybe_email_user("u@e.com", subject="S", body="B")
