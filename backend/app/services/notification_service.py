import logging
import os
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings as get_app_settings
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
    base = os.environ.get("PUBLIC_BASE_URL", "http://localhost:8000")
    return f"{base}{relative_path}"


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
) -> None:
    result = await db.execute(
        select(CompanySetting).where(CompanySetting.company_id == company_id)
    )
    settings = result.scalar_one_or_none()

    if settings is None or not settings.notification_enabled:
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

    if settings.line_notify_token:
        if snapshot_full:
            await send_line_notify_with_image(
                settings.line_notify_token, message, snapshot_full,
            )
        else:
            await send_line_notify(settings.line_notify_token, message)

    if settings.webhook_url:
        await send_webhook(settings.webhook_url, {
            "event_type": event_type,
            "company_id": str(company_id),
            "matched_names": matched_names,
            "snapshot_url": snapshot_full,
            **event_data,
        })

    email_cfg = channels.get("email") if isinstance(channels.get("email"), dict) else {}
    if email_cfg.get("enabled"):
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
            for rcp in recipients:
                try:
                    await provider.send(rcp, subject, message, html_body=html_body)
                except Exception:
                    logger.exception("Email notify failed for %s", rcp)

    telegram_config = channels.get("telegram")
    if telegram_config and telegram_config.get("bot_token") and telegram_config.get("chat_id"):
        from app.services.notification_providers import TelegramProvider
        tg = TelegramProvider(telegram_config["bot_token"], telegram_config["chat_id"])
        if snapshot_full:
            await tg.send_photo(telegram_config["chat_id"], f"[AI Vision] {event_type}", message, snapshot_full)
        else:
            await tg.send(telegram_config["chat_id"], f"[AI Vision] {event_type}", message)

    discord_url = channels.get("discord_webhook_url")
    if discord_url:
        from app.services.notification_providers import DiscordProvider
        dc = DiscordProvider()
        await dc.send(discord_url, f"[AI Vision] {event_type}", message, image_url=snapshot_full)
