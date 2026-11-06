"""Notification providers — SMS stub + mocked email/webhook/LINE."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.notification_providers import (
    DiscordProvider,
    EmailProvider,
    LineNotifyProvider,
    NotificationProvider,
    SMSProvider,
    TelegramProvider,
    WebhookProvider,
)


@pytest.mark.asyncio
async def test_base_provider_not_implemented():
    with pytest.raises(NotImplementedError):
        await NotificationProvider().send("a", "b", "c")


@pytest.mark.asyncio
async def test_sms_stub_always_fails():
    out = await SMSProvider().send("+66", "subj", "hi")
    assert out["success"] is False
    assert out["provider"] == "sms"


@pytest.mark.asyncio
async def test_email_provider_success_and_failure():
    provider = EmailProvider("smtp.test", 587, "u", "p")
    with patch("app.services.notification_providers.smtplib.SMTP") as smtp_cls:
        server = MagicMock()
        smtp_cls.return_value.__enter__.return_value = server
        ok = await provider.send("a@b.c", "hi", "body", html_body="<b>x</b>")
        assert ok["success"] is True
        server.send_message.assert_called()

    with patch(
        "app.services.notification_providers.smtplib.SMTP",
        side_effect=OSError("down"),
    ):
        bad = await provider.send("a@b.c", "hi", "body")
        assert bad["success"] is False


@pytest.mark.asyncio
async def test_webhook_provider(monkeypatch):
    provider = WebhookProvider()

    class _Resp:
        status_code = 204

    class _Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, *a, **k):
            return _Resp()

    monkeypatch.setattr(
        "app.services.notification_providers.httpx.AsyncClient", lambda **k: _Client()
    )
    out = await provider.send("https://hooks.example/x", "s", "m", data={"k": 1})
    assert out["success"] is True


def _async_client(resp: MagicMock):
    client = AsyncMock()
    client.post = AsyncMock(return_value=resp)
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)
    return client


@pytest.mark.asyncio
async def test_line_telegram_discord_providers():
    with patch("app.services.notification_providers.httpx.AsyncClient") as client_cls:
        client_cls.return_value = _async_client(MagicMock(status_code=200))
        assert (await LineNotifyProvider(token="tok").send("x", "s", "hello"))[
            "success"
        ] is True

        resp = MagicMock(status_code=200)
        resp.json.return_value = {"ok": True}
        client_cls.return_value = _async_client(resp)
        tg = TelegramProvider("bot", "chat")
        assert (await tg.send("chat", "s", "m"))["success"] is True
        assert (await tg.send_photo("chat", "s", "cap", "https://img"))["success"]

        client_cls.return_value = _async_client(MagicMock(status_code=204))
        assert (
            await DiscordProvider().send(
                "https://discord.com/api/webhooks/x", "s", "m", image_url="https://i"
            )
        )["success"] is True
