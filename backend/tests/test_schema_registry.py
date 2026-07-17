"""Schema Registry registration (Phase G3) — mocked httpx, no real SR."""

import json

import pytest

from app.services import schema_registry as sr
from app.schemas.event_envelope import event_schema_json


def test_schema_is_valid_json_schema_with_required():
    schema = json.loads(event_schema_json())
    assert schema["type"] == "object"
    assert set(schema["required"]) == {"pipeline_id", "company_id"}


@pytest.mark.asyncio
async def test_register_noop_without_url(monkeypatch):
    monkeypatch.delenv("SCHEMA_REGISTRY_URL", raising=False)
    assert await sr.register_event_schema() is False


@pytest.mark.asyncio
async def test_register_success_posts_json_schema(monkeypatch):
    monkeypatch.setenv("SCHEMA_REGISTRY_URL", "http://sr:8081")
    captured: dict = {}

    class FakeResp:
        status_code = 200
        text = ""

        def json(self):
            return {"id": 7}

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, json=None, headers=None):
            captured["url"] = url
            captured["body"] = json
            return FakeResp()

    monkeypatch.setattr(sr.httpx, "AsyncClient", FakeClient)
    ok = await sr.register_event_schema()
    assert ok is True
    assert captured["url"].endswith("/subjects/ai_vision.events-value/versions")
    assert captured["body"]["schemaType"] == "JSON"


@pytest.mark.asyncio
async def test_register_fail_soft_on_unreachable(monkeypatch):
    monkeypatch.setenv("SCHEMA_REGISTRY_URL", "http://sr:8081")

    class BoomClient:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, *a, **k):
            raise RuntimeError("registry unreachable")

    monkeypatch.setattr(sr.httpx, "AsyncClient", BoomClient)
    # Must not raise into startup.
    assert await sr.register_event_schema() is False
