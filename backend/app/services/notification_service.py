import logging
import os
import time
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings as get_app_settings
from app.core.exceptions import BadRequestException
from app.models.setting import CompanySetting
from app.models.vision import Camera

logger = logging.getLogger(__name__)


async def _resolve_camera_name(
    db: AsyncSession, company_id: UUID, camera_raw: object,
) -> str | None:
    if not camera_raw:
        return None
    try:
        cam_id = UUID(str(camera_raw))
    except (ValueError, TypeError):
        return None
    r = await db.execute(
        select(Camera.name).where(
            Camera.id == cam_id,
            Camera.company_id == company_id,
        )
    )
    return r.scalar_one_or_none()

LINE_NOTIFY_URL = "https://notify-api.line.me/api/notify"


def _extract_matched_names(event_data: dict) -> list[str]:
    """Pull matched user names from face detections in event payload."""
    payload = event_data.get("payload") or {}
    detections = payload.get("detections") or []
    names = []
    for det in detections:
        label = det.get("label", "")
        if not label.startswith("face"):
            continue
        user = det.get("matched_user")
        if user:
            names.append(user)
        elif "Unknown" in label:
            names.append("Unknown Person")
    return names


def _build_snapshot_url(relative_path: str) -> str:
    """Build a full URL for the snapshot accessible from outside."""
    from app.services.media_storage import resolve_media_url

    resolved = resolve_media_url(relative_path) or relative_path
    if resolved.startswith("http://") or resolved.startswith("https://"):
        return resolved
    base = os.environ.get("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/")
    if not resolved.startswith("/"):
        resolved = f"/{resolved}"
    return f"{base}{resolved}"


def _channel_allowed(
    ch: str,
    pipeline_notify: dict[str, Any] | None,
) -> bool:
    """Respect per-pipeline ``ai_config.notify.channel_subset``; empty list = no channels."""
    if not pipeline_notify or not isinstance(pipeline_notify, dict):
        return True
    cs = pipeline_notify.get("channel_subset")
    if cs is None:
        return True
    if not isinstance(cs, list):
        return True
    allowed = {str(x).strip().lower() for x in cs if str(x).strip()}
    if not allowed:
        return False
    return ch in allowed


def _pipeline_notify_allows(
    pipeline_notify: dict[str, Any] | None, event_type: str,
) -> bool:
    """Respect per-pipeline ``ai_config.notify.enabled`` and ``for_event_types``."""
    if not pipeline_notify or not isinstance(pipeline_notify, dict):
        return True
    if pipeline_notify.get("enabled") is False:
        return False
    et = pipeline_notify.get("for_event_types")
    if not et or not isinstance(et, list):
        return True
    allowed = {str(x).strip().casefold() for x in et if isinstance(x, str) and str(x).strip()}
    if not allowed:
        return True
    return str(event_type).strip().casefold() in allowed


async def send_line_notify(token: str, message: str) -> bool:
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                LINE_NOTIFY_URL,
                headers={"Authorization": f"Bearer {token}"},
                data={"message": message},
                timeout=10.0,
            )
            if response.status_code == 200:
                logger.info("LINE notification sent successfully")
                return True
            logger.warning("LINE notify failed: %s", response.text)
            return False
    except Exception:
        logger.exception("Failed to send LINE notification")
        return False


async def send_line_notify_with_image(token: str, message: str, image_url: str) -> bool:
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                LINE_NOTIFY_URL,
                headers={"Authorization": f"Bearer {token}"},
                data={
                    "message": message,
                    "imageThumbnail": image_url,
                    "imageFullsize": image_url,
                },
                timeout=10.0,
            )
            return response.status_code == 200
    except Exception:
        logger.exception("Failed to send LINE notification with image")
        return False


async def send_webhook(url: str, payload: dict) -> bool:
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                url,
                json=payload,
                timeout=10.0,
            )
            if response.status_code < 300:
                logger.info("Webhook sent to %s", url)
                return True
            logger.warning("Webhook failed: %s %s", response.status_code, response.text)
            return False
    except Exception:
        logger.exception("Failed to send webhook to %s", url)
        return False


async def notify_event(
    db: AsyncSession,
    company_id: UUID,
    event_type: str,
    event_data: dict,
    pipeline_notify: dict[str, Any] | None = None,
    event_id: UUID | None = None,
    company_settings: CompanySetting | None = None,
) -> None:
    from app.services.notification_delivery_service import record_delivery

    async def _log(
        channel: str,
        status: str,
        latency_ms: float | None = None,
        error_detail: str | None = None,
    ) -> None:
        await record_delivery(
            db,
            company_id=company_id,
            event_id=event_id,
            channel=channel,
            status=status,
            latency_ms=latency_ms,
            error_detail=error_detail,
        )

    if company_settings is not None:
        settings = company_settings
    else:
        result = await db.execute(
            select(CompanySetting).where(CompanySetting.company_id == company_id)
        )
        settings = result.scalar_one_or_none()

    if settings is None or not settings.notification_enabled:
        return
    if not _pipeline_notify_allows(pipeline_notify, event_type):
        return

    channels = settings.notification_channels or {}
    cam_name = await _resolve_camera_name(db, company_id, event_data.get("camera_id"))

    matched_names = _extract_matched_names(event_data)
    snapshot_url = event_data.get("snapshot_url")
    snapshot_full = _build_snapshot_url(snapshot_url) if snapshot_url else None

    if matched_names:
        people_str = ", ".join(matched_names)
        message = (
            f"\n[AI Vision Alert]\n"
            f"Type: {event_type}\n"
            f"Detected: {people_str}\n"
            f"Confidence: {event_data.get('confidence', 'N/A')}\n"
            f"Pipeline: {event_data.get('pipeline_id', 'N/A')}\n"
            f"Time: {event_data.get('timestamp', 'N/A')}"
        )
    else:
        message = (
            f"\n[AI Vision Alert]\n"
            f"Type: {event_type}\n"
            f"Confidence: {event_data.get('confidence', 'N/A')}\n"
            f"Pipeline: {event_data.get('pipeline_id', 'N/A')}\n"
            f"Time: {event_data.get('timestamp', 'N/A')}"
        )
    if snapshot_full:
        message += f"\nSnapshot: {snapshot_full}"
    if cam_name:
        message += f"\nCamera: {cam_name}"

    if settings.line_notify_token and _channel_allowed("line", pipeline_notify):
        t0 = time.perf_counter()
        try:
            if snapshot_full:
                ok = await send_line_notify_with_image(
                    settings.line_notify_token, message, snapshot_full,
                )
            else:
                ok = await send_line_notify(settings.line_notify_token, message)
            await _log(
                "line",
                "success" if ok else "failed",
                latency_ms=(time.perf_counter() - t0) * 1000.0,
            )
        except Exception as exc:
            await _log("line", "failed", error_detail=str(exc))
            logger.exception("LINE notify failed")
    elif settings.line_notify_token:
        await _log("line", "skipped")

    if settings.webhook_url and _channel_allowed("webhook", pipeline_notify):
        t0 = time.perf_counter()
        try:
            ok = await send_webhook(settings.webhook_url, {
                "event_type": event_type,
                "company_id": str(company_id),
                "matched_names": matched_names,
                "snapshot_url": snapshot_full,
                **event_data,
            })
            await _log(
                "webhook",
                "success" if ok else "failed",
                latency_ms=(time.perf_counter() - t0) * 1000.0,
            )
        except Exception as exc:
            await _log("webhook", "failed", error_detail=str(exc))
            logger.exception("Webhook notify failed")

    email_cfg = channels.get("email") if isinstance(channels.get("email"), dict) else {}
    if email_cfg.get("enabled") and _channel_allowed("email", pipeline_notify):
        raw_rcp = email_cfg.get("recipients") or []
        if isinstance(raw_rcp, str):
            recipients = [
                p.strip() for p in raw_rcp.replace(";", ",").split(",") if p.strip()
            ]
        elif isinstance(raw_rcp, list):
            recipients = [str(p).strip() for p in raw_rcp if str(p).strip()]
        else:
            recipients = []
        app_cfg = get_app_settings()
        if recipients and app_cfg.SMTP_HOST and app_cfg.SMTP_USER and app_cfg.SMTP_PASSWORD:
            from app.services.notification_providers import EmailProvider

            provider = EmailProvider(
                app_cfg.SMTP_HOST,
                int(app_cfg.SMTP_PORT or 587),
                app_cfg.SMTP_USER,
                app_cfg.SMTP_PASSWORD,
                from_email=app_cfg.SMTP_FROM or app_cfg.SMTP_USER,
            )
            subject = f"[AI Vision] {event_type}"
            html_body = f"<pre style='font-family:monospace'>{message}</pre>"
            t0 = time.perf_counter()
            email_ok = False
            for rcp in recipients:
                try:
                    r = await provider.send(rcp, subject, message, html_body=html_body)
                    email_ok = email_ok or bool(r.get("success"))
                except Exception as exc:
                    await _log("email", "failed", error_detail=str(exc))
                    logger.exception("Email notify failed for %s", rcp)
            if email_ok:
                await _log(
                    "email",
                    "success",
                    latency_ms=(time.perf_counter() - t0) * 1000.0,
                )

    telegram_config = channels.get("telegram")
    if (
        _channel_allowed("telegram", pipeline_notify)
        and telegram_config
        and telegram_config.get("bot_token")
        and telegram_config.get("chat_id")
    ):
        from app.services.notification_providers import TelegramProvider
        tg = TelegramProvider(telegram_config["bot_token"], telegram_config["chat_id"])
        t0 = time.perf_counter()
        try:
            if snapshot_full:
                r = await tg.send_photo(
                    telegram_config["chat_id"],
                    f"[AI Vision] {event_type}",
                    message,
                    snapshot_full,
                )
            else:
                r = await tg.send(
                    telegram_config["chat_id"],
                    f"[AI Vision] {event_type}",
                    message,
                )
            ok = bool(r.get("success"))
            await _log(
                "telegram",
                "success" if ok else "failed",
                latency_ms=(time.perf_counter() - t0) * 1000.0,
            )
        except Exception as exc:
            await _log("telegram", "failed", error_detail=str(exc))
            logger.exception("Telegram notify failed")

    discord_url = channels.get("discord_webhook_url")
    if discord_url and _channel_allowed("discord", pipeline_notify):
        from app.services.notification_providers import DiscordProvider
        dc = DiscordProvider()
        t0 = time.perf_counter()
        try:
            r = await dc.send(
                discord_url,
                f"[AI Vision] {event_type}",
                message,
                image_url=snapshot_full,
            )
            ok = bool(r.get("success"))
            await _log(
                "discord",
                "success" if ok else "failed",
                latency_ms=(time.perf_counter() - t0) * 1000.0,
            )
        except Exception as exc:
            await _log("discord", "failed", error_detail=str(exc))
            logger.exception("Discord notify failed")


_TEST_MESSAGE = (
    "[AI Vision] Test notification\n"
    "This is a connectivity test from your company settings.\n"
    "If you received this, the channel is configured correctly."
)


async def test_notification_channel(
    db: AsyncSession,
    company_id: UUID,
    channel: str,
) -> dict[str, object]:
    """
    Send a single test message on the requested channel using stored company settings.
    Raises BadRequestException when the channel is not configured.
    """
    ch = (channel or "").strip().lower()
    if ch not in {"line", "webhook", "email", "telegram", "discord"}:
        raise BadRequestException(detail=f"Unsupported test channel: {channel!r}")

    from app.services import setting_service

    settings = await setting_service.get_settings(db, company_id)
    channels = settings.notification_channels or {}

    t0 = time.perf_counter()
    latency_ms = 0.0

    if ch == "line":
        token = (settings.line_notify_token or "").strip()
        if not token:
            raise BadRequestException(detail="LINE Notify token is not set")
        ok = await send_line_notify(token, _TEST_MESSAGE)
        latency_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "success": ok,
            "channel": ch,
            "latency_ms": round(latency_ms, 2),
            "detail": None if ok else "LINE Notify API returned non-200",
        }

    if ch == "webhook":
        url = (settings.webhook_url or "").strip()
        if not url:
            raise BadRequestException(detail="Webhook URL is not set")
        ok = await send_webhook(url, {
            "source": "ai_vision_test",
            "message": _TEST_MESSAGE,
            "company_id": str(company_id),
        })
        latency_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "success": ok,
            "channel": ch,
            "latency_ms": round(latency_ms, 2),
            "detail": None if ok else "Webhook POST did not return 2xx",
        }

    if ch == "email":
        email_cfg = channels.get("email") if isinstance(channels.get("email"), dict) else {}
        if not email_cfg.get("enabled"):
            raise BadRequestException(detail="Email alerts are not enabled in notification channels")
        raw_rcp = email_cfg.get("recipients") or []
        if isinstance(raw_rcp, str):
            recipients = [
                p.strip() for p in raw_rcp.replace(";", ",").split(",") if p.strip()
            ]
        elif isinstance(raw_rcp, list):
            recipients = [str(p).strip() for p in raw_rcp if str(p).strip()]
        else:
            recipients = []
        if not recipients:
            raise BadRequestException(detail="No email recipients configured")
        app_cfg = get_app_settings()
        if not (
            app_cfg.SMTP_HOST
            and app_cfg.SMTP_USER
            and app_cfg.SMTP_PASSWORD
        ):
            raise BadRequestException(
                detail="SMTP is not configured on the server (SMTP_HOST / SMTP_USER / SMTP_PASSWORD)",
            )
        from app.services.notification_providers import EmailProvider

        provider = EmailProvider(
            app_cfg.SMTP_HOST,
            int(app_cfg.SMTP_PORT or 587),
            app_cfg.SMTP_USER,
            app_cfg.SMTP_PASSWORD,
            from_email=app_cfg.SMTP_FROM or app_cfg.SMTP_USER,
        )
        r = await provider.send(
            recipients[0],
            "[AI Vision] Test notification",
            _TEST_MESSAGE,
            html_body=f"<pre>{_TEST_MESSAGE}</pre>",
        )
        latency_ms = (time.perf_counter() - t0) * 1000.0
        ok = bool(r.get("success"))
        return {
            "success": ok,
            "channel": ch,
            "latency_ms": round(latency_ms, 2),
            "detail": None if ok else str(r.get("error") or "email send failed"),
        }

    if ch == "telegram":
        telegram_config = channels.get("telegram")
        if not isinstance(telegram_config, dict):
            raise BadRequestException(detail="Telegram is not configured in notification channels")
        bot_token = telegram_config.get("bot_token")
        chat_id = telegram_config.get("chat_id")
        if not bot_token or not chat_id:
            raise BadRequestException(detail="Telegram bot_token or chat_id is missing")
        from app.services.notification_providers import TelegramProvider

        tg = TelegramProvider(str(bot_token), str(chat_id))
        r = await tg.send(str(chat_id), "[AI Vision] Test", _TEST_MESSAGE)
        latency_ms = (time.perf_counter() - t0) * 1000.0
        ok = bool(r.get("success"))
        return {
            "success": ok,
            "channel": ch,
            "latency_ms": round(latency_ms, 2),
            "detail": None if ok else str(r.get("error") or "telegram API error"),
        }

    if ch == "discord":
        discord_url = channels.get("discord_webhook_url")
        if not discord_url or not str(discord_url).strip():
            raise BadRequestException(detail="Discord webhook URL is not set in notification channels")
        from app.services.notification_providers import DiscordProvider

        dc = DiscordProvider()
        r = await dc.send(str(discord_url).strip(), "[AI Vision] Test", _TEST_MESSAGE)
        latency_ms = (time.perf_counter() - t0) * 1000.0
        ok = bool(r.get("success"))
        return {
            "success": ok,
            "channel": ch,
            "latency_ms": round(latency_ms, 2),
            "detail": None if ok else str(r.get("error") or "discord webhook error"),
        }

    raise BadRequestException(detail="Unsupported channel")
