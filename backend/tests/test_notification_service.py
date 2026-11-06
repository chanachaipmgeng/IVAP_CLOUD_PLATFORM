"""Tests for event notification helpers."""

from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.setting import CompanySetting
from app.models.user import User
from app.models.vision import Camera
from app.services.notification_service import notify_event


@pytest.mark.asyncio
async def test_notify_event_sends_email_when_configured(
    db_session: AsyncSession,
    company_admin_user: User,
):
    company_id = company_admin_user.company_id
    assert company_id is not None

    cam = Camera(
        id=uuid4(),
        company_id=company_id,
        location_id=None,
        name="Front Gate",
        description=None,
        stream_url="rtsp://example/stream",
        protocol="rtsp",
        is_active=True,
    )
    db_session.add(cam)
    settings = CompanySetting(
        company_id=company_id,
        notification_enabled=True,
        line_notify_token=None,
        webhook_url=None,
        notification_channels={
            "email": {
                "enabled": True,
                "recipients": ["alerts@example.com"],
            },
        },
    )
    db_session.add(settings)
    await db_session.commit()

    event_data = {
        "pipeline_id": str(uuid4()),
        "company_id": str(company_id),
        "camera_id": str(cam.id),
        "event_type": "yolov8_detection",
        "confidence": 0.9,
        "timestamp": "2026-01-01T00:00:00Z",
        "snapshot_url": None,
    }

    mock_send = AsyncMock(return_value={"success": True, "provider": "email"})
    cfg = type(
        "Cfg",
        (),
        {
            "SMTP_HOST": "smtp.test",
            "SMTP_PORT": 587,
            "SMTP_USER": "u",
            "SMTP_PASSWORD": "p",
            "SMTP_FROM": "noreply@test",
        },
    )()
    with (
        patch("app.services.notification_service.get_app_settings", return_value=cfg),
        patch("app.services.notification_providers.EmailProvider") as ep_cls,
    ):
        ep_cls.return_value.send = mock_send
        await notify_event(db_session, company_id, "yolov8_detection", event_data)

    ep_cls.assert_called_once()
    assert mock_send.await_count == 1
    args, kwargs = mock_send.call_args
    assert args[0] == "alerts@example.com"
    assert "Front Gate" in args[2] or "Front Gate" in kwargs.get("html_body", "")


@pytest.mark.asyncio
async def test_notify_event_skips_when_pipeline_disabled(
    db_session: AsyncSession,
    company_admin_user: User,
):
    company_id = company_admin_user.company_id
    assert company_id is not None
    settings = CompanySetting(
        company_id=company_id,
        notification_enabled=True,
        line_notify_token="t",
        webhook_url=None,
        notification_channels={},
    )
    db_session.add(settings)
    await db_session.commit()
    event_data = {
        "company_id": str(company_id),
        "event_type": "x",
    }
    with patch(
        "app.services.notification_service.send_line_notify",
        new=AsyncMock(return_value=True),
    ) as mock_line:
        await notify_event(
            db_session,
            company_id,
            "yolov8_detection",
            event_data,
            pipeline_notify={"enabled": False},
        )
    mock_line.assert_not_called()


@pytest.mark.asyncio
async def test_notify_event_skips_mismatched_event_type(
    db_session: AsyncSession,
    company_admin_user: User,
):
    company_id = company_admin_user.company_id
    assert company_id is not None
    settings = CompanySetting(
        company_id=company_id,
        notification_enabled=True,
        line_notify_token="t",
        webhook_url=None,
        notification_channels={},
    )
    db_session.add(settings)
    await db_session.commit()
    with patch(
        "app.services.notification_service.send_line_notify",
        new=AsyncMock(return_value=True),
    ) as mock_line:
        await notify_event(
            db_session,
            company_id,
            "other",
            {"company_id": str(company_id)},
            pipeline_notify={"for_event_types": ["face_recognition"]},
        )
    mock_line.assert_not_called()


@pytest.mark.asyncio
async def test_notify_event_respects_channel_subset(
    db_session: AsyncSession,
    company_admin_user: User,
):
    company_id = company_admin_user.company_id
    assert company_id is not None
    settings = CompanySetting(
        company_id=company_id,
        notification_enabled=True,
        line_notify_token="t",
        webhook_url="https://example.com/hook",
        notification_channels={},
    )
    db_session.add(settings)
    await db_session.commit()
    with (
        patch(
            "app.services.notification_service.send_line_notify",
            new=AsyncMock(return_value=True),
        ) as mock_line,
        patch(
            "app.services.notification_service.send_webhook",
            new=AsyncMock(return_value=True),
        ) as mock_wh,
    ):
        await notify_event(
            db_session,
            company_id,
            "yolov8_detection",
            {"company_id": str(company_id)},
            pipeline_notify={"channel_subset": ["webhook"]},
        )
    mock_line.assert_not_called()
    mock_wh.assert_called_once()
