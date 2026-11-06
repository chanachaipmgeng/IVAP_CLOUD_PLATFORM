"""
Pluggable notification providers – a common interface with concrete
implementations for Email, SMS (stub), Webhook and LINE Notify.
"""

import logging
import smtplib
from datetime import UTC, datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class NotificationProvider:
    """Abstract base for notification channels."""

    async def send(
        self, recipient: str, subject: str, message: str, **kwargs: Any
    ) -> dict[str, Any]:
        raise NotImplementedError


class EmailProvider(NotificationProvider):
    def __init__(
        self,
        smtp_server: str,
        smtp_port: int,
        username: str,
        password: str,
        *,
        from_email: str | None = None,
    ):
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.username = username
        self.password = password
        self.from_email = from_email or username

    async def send(
        self, recipient: str, subject: str, message: str, **kwargs: Any
    ) -> dict[str, Any]:
        try:
            msg = MIMEMultipart("alternative")
            msg["From"] = kwargs.get("from_email") or self.from_email
            msg["To"] = recipient
            msg["Subject"] = subject
            msg.attach(MIMEText(message, "plain", "utf-8"))
            html = kwargs.get("html_body")
            if html:
                msg.attach(MIMEText(html, "html", "utf-8"))
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.username, self.password)
                server.send_message(msg)
            return {"success": True, "provider": "email"}
        except Exception as exc:
            logger.error("Email send failed: %s", exc)
            return {"success": False, "provider": "email", "error": str(exc)}


class SMSProvider(NotificationProvider):
    """SMS gateway stub — not a live provider.

    Always reports failure so callers never treat SMS as delivered. Wire a real
    gateway and gate it behind ``ENABLE_SMS_GATEWAY=1`` before returning success.
    """

    async def send(
        self, recipient: str, subject: str, message: str, **kwargs: Any
    ) -> dict[str, Any]:
        logger.warning(
            "[SMS stub] refusing send to=%s — SMS gateway not configured "
            "(ENABLE_SMS_GATEWAY + provider credentials required)",
            recipient,
        )
        return {
            "success": False,
            "provider": "sms",
            "error": "SMS gateway not configured",
        }


class WebhookProvider(NotificationProvider):
    async def send(
        self, recipient: str, subject: str, message: str, **kwargs: Any
    ) -> dict[str, Any]:
        try:
            payload = {"subject": subject, "message": message, **kwargs.get("data", {})}
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(recipient, json=payload)
            return {
                "success": resp.status_code < 400,
                "provider": "webhook",
                "status": resp.status_code,
            }
        except Exception as exc:
            logger.error("Webhook failed: %s", exc)
            return {"success": False, "provider": "webhook", "error": str(exc)}


class LineNotifyProvider(NotificationProvider):
    def __init__(self, token: str):
        self.token = token

    async def send(
        self, recipient: str, subject: str, message: str, **kwargs: Any
    ) -> dict[str, Any]:
        try:
            url = "https://notify-api.line.me/api/notify"
            headers = {"Authorization": f"Bearer {self.token}"}
            body = f"{subject}\n{message}" if subject else message
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(url, headers=headers, data={"message": body})
            return {
                "success": resp.status_code == 200,
                "provider": "line",
                "status": resp.status_code,
            }
        except Exception as exc:
            logger.error("LINE Notify failed: %s", exc)
            return {"success": False, "provider": "line", "error": str(exc)}


class TelegramProvider(NotificationProvider):
    """Send notifications via Telegram Bot API."""

    def __init__(self, bot_token: str, chat_id: str):
        self.bot_token = bot_token
        self.chat_id = chat_id

    async def send(
        self, recipient: str, subject: str, message: str, **kwargs: Any
    ) -> dict[str, Any]:
        try:
            url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
            text = f"*{subject}*\n{message}" if subject else message
            payload = {
                "chat_id": recipient or self.chat_id,
                "text": text,
                "parse_mode": "Markdown",
            }
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(url, json=payload)
            ok = resp.status_code == 200 and resp.json().get("ok", False)
            return {"success": ok, "provider": "telegram", "status": resp.status_code}
        except Exception as exc:
            logger.error("Telegram send failed: %s", exc)
            return {"success": False, "provider": "telegram", "error": str(exc)}

    async def send_photo(
        self, recipient: str, subject: str, caption: str, photo_url: str
    ) -> dict[str, Any]:
        try:
            url = f"https://api.telegram.org/bot{self.bot_token}/sendPhoto"
            payload = {
                "chat_id": recipient or self.chat_id,
                "photo": photo_url,
                "caption": f"*{subject}*\n{caption}" if subject else caption,
                "parse_mode": "Markdown",
            }
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.post(url, json=payload)
            ok = resp.status_code == 200 and resp.json().get("ok", False)
            return {"success": ok, "provider": "telegram", "status": resp.status_code}
        except Exception as exc:
            logger.error("Telegram send_photo failed: %s", exc)
            return await self.send(recipient, subject, caption)


class DiscordProvider(NotificationProvider):
    """Send notifications via Discord webhook."""

    async def send(
        self, recipient: str, subject: str, message: str, **kwargs: Any
    ) -> dict[str, Any]:
        try:
            embed: dict[str, Any] = {
                "title": subject or "AI Vision Alert",
                "description": message,
                "color": 0xFF4444,
                "timestamp": datetime.now(UTC).isoformat(),
            }
            image_url = kwargs.get("image_url")
            if image_url:
                embed["image"] = {"url": image_url}
            payload = {"embeds": [embed]}
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(recipient, json=payload)
            return {
                "success": resp.status_code < 400,
                "provider": "discord",
                "status": resp.status_code,
            }
        except Exception as exc:
            logger.error("Discord webhook failed: %s", exc)
            return {"success": False, "provider": "discord", "error": str(exc)}
