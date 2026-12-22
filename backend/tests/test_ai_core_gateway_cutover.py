"""AI core LLM gateway client (mocked :8088 / mgmt proxy)."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-unit-tests-32chars")
os.environ.setdefault("RATELIMIT_STORAGE_URI", "memory://")

from app.core.config import get_settings
from app.services.ai_core.client import (
    AsyncAiCoreClient,
    get_ai_core_client,
    reset_ai_core_client,
)
from app.services.ai_core.flags import ai_core_enabled


@pytest.fixture(autouse=True)
def _reset(monkeypatch: pytest.MonkeyPatch):
    reset_ai_core_client()
    monkeypatch.setenv("AI_CORE_URL", "")
    monkeypatch.setenv("AI_CORE_MGMT_URL", "")
    monkeypatch.setenv("AI_CORE_API_KEY", "")
    get_settings.cache_clear()
    yield
    reset_ai_core_client()
    get_settings.cache_clear()


def test_gateway_disabled_by_default():
    assert ai_core_enabled() is False


def test_gateway_requires_url_and_key(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AI_CORE_URL", "http://127.0.0.1:8088")
    monkeypatch.setenv("AI_CORE_API_KEY", "")
    get_settings.cache_clear()
    assert ai_core_enabled() is False

    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    get_settings.cache_clear()
    assert ai_core_enabled() is True


def test_gateway_via_mgmt(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AI_CORE_MGMT_URL", "http://127.0.0.1:8093")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    get_settings.cache_clear()
    assert ai_core_enabled() is True
    client = get_ai_core_client()
    assert client.base_url == "http://127.0.0.1:8093/v1/core/gateway"


@pytest.mark.asyncio
async def test_generate_posts_llm(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AI_CORE_URL", "http://127.0.0.1:8088")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    get_settings.cache_clear()

    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {"text": "ok", "model": "mock"}

    client = AsyncAiCoreClient("http://127.0.0.1:8088", "dev-key")
    with patch.object(
        client._client, "post", new=AsyncMock(return_value=mock_resp)
    ) as post:
        out = await client.generate([{"role": "user", "content": "hi"}])
    assert out["text"] == "ok"
    post.assert_awaited_once()
    assert post.await_args.args[0] == "/v1/llm/generate"
    await client.aclose()


@pytest.mark.asyncio
async def test_stream_parses_sse(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AI_CORE_URL", "http://127.0.0.1:8088")
    monkeypatch.setenv("AI_CORE_API_KEY", "dev-key")
    get_settings.cache_clear()

    lines = [
        "event: token",
        'data: {"text":"Hel"}',
        "event: done",
        'data: {"ok":true}',
    ]

    class _Stream:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        def raise_for_status(self):
            return None

        async def aiter_lines(self):
            for line in lines:
                yield line

    client = AsyncAiCoreClient("http://127.0.0.1:8088", "dev-key")
    with patch.object(client._client, "stream", return_value=_Stream()):
        events = [
            evt async for evt in client.stream([{"role": "user", "content": "hi"}])
        ]
    assert events[0] == {"event": "token", "data": {"text": "Hel"}}
    assert events[1] == {"event": "done", "data": {"ok": True}}
    await client.aclose()
