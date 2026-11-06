"""Tests for integration media delivery (multipart / S3 presigned)."""

from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services import integration_media
from app.services.integration_media import MediaAttachment
from app.services.integration_transports import HttpWebhookTransport, TransportContext


def test_normalize_media_delivery_mode_invalid():
    with pytest.raises(ValueError, match="Unsupported"):
        integration_media.normalize_media_delivery_mode("ftp")


def test_validate_http_multipart_requires_webhook():
    with pytest.raises(ValueError, match="http_webhook"):
        integration_media.validate_media_delivery_for_transport(
            "kafka_topic", "http_multipart"
        )


def test_validate_http_multipart_rejects_batch():
    with pytest.raises(ValueError, match="batch"):
        integration_media.validate_media_delivery_for_transport(
            "http_webhook", "http_multipart", batch_enabled=True
        )


def test_validate_s3_requires_flag(monkeypatch):
    monkeypatch.delenv("ENABLE_INTEGRATION_S3_MEDIA", raising=False)
    monkeypatch.delenv("INTEGRATION_S3_BUCKET", raising=False)
    with pytest.raises(ValueError, match="s3_presigned"):
        integration_media.validate_media_delivery_for_transport(
            "http_webhook", "s3_presigned"
        )


def test_collect_media_attachments(tmp_path, monkeypatch):
    monkeypatch.setenv("SNAPSHOTS_DIR", str(tmp_path))
    snap = tmp_path / "a.jpg"
    snap.write_bytes(b"fake-jpeg")
    event = SimpleNamespace(snapshot_url="/snapshots/a.jpg", clip_url=None)
    attachments = integration_media.collect_media_attachments(event)
    assert len(attachments) == 1
    assert attachments[0].field_name == "snapshot"


@pytest.mark.asyncio
async def test_prepare_outbound_media_multipart(tmp_path, monkeypatch):
    monkeypatch.setenv("SNAPSHOTS_DIR", str(tmp_path))
    snap = tmp_path / "a.jpg"
    snap.write_bytes(b"fake-jpeg")
    event = SimpleNamespace(
        id=uuid4(),
        company_id=uuid4(),
        snapshot_url="/snapshots/a.jpg",
        clip_url=None,
    )
    endpoint = SimpleNamespace(media_delivery_mode="http_multipart")
    outbound = {"image": "http://localhost:8000/snapshots/a.jpg"}
    payload, attachments = await integration_media.prepare_outbound_media(
        event, endpoint, outbound
    )
    assert payload == outbound
    assert len(attachments) == 1


@pytest.mark.asyncio
async def test_apply_s3_presigned_replaces_urls(monkeypatch, tmp_path):
    monkeypatch.setenv("ENABLE_INTEGRATION_S3_MEDIA", "1")
    monkeypatch.setenv("INTEGRATION_S3_BUCKET", "test-bucket")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://api.example.com")

    async def _fake_upload(local_path, object_key):
        return f"https://s3.example.com/{object_key}?sig=test"

    monkeypatch.setattr(integration_media, "upload_presigned_url", _fake_upload)

    snap = tmp_path / "a.jpg"
    snap.write_bytes(b"x")
    monkeypatch.setenv("SNAPSHOTS_DIR", str(tmp_path))

    event = SimpleNamespace(
        id=uuid4(),
        company_id=uuid4(),
        snapshot_url="/snapshots/a.jpg",
        clip_url=None,
    )
    attachments = integration_media.collect_media_attachments(event)
    outbound = {"imageUrl": "https://api.example.com/snapshots/a.jpg"}
    updated = await integration_media.apply_s3_presigned_media(
        outbound, event, attachments
    )
    assert updated["imageUrl"].startswith("https://s3.example.com/")


@pytest.mark.asyncio
async def test_http_multipart_transport(monkeypatch, tmp_path):
    captured: dict = {}

    class FakeResponse:
        status_code = 200
        text = "ok"

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, **kwargs):
            captured.update(kwargs)
            return FakeResponse()

    monkeypatch.setattr(
        "app.services.integration_transports.httpx.AsyncClient",
        lambda **kw: FakeClient(),
    )
    monkeypatch.setattr(
        "app.services.integration_transports.validate_integration_endpoint_url_at_send",
        lambda url: url,
    )

    snap = tmp_path / "snap.jpg"
    snap.write_bytes(b"jpeg")
    endpoint = SimpleNamespace(
        endpoint_url="https://partner.example/hook",
        transport_type="http_webhook",
    )
    attachments = [
        MediaAttachment("snapshot", str(snap), "snap.jpg", "image/jpeg"),
    ]
    ctx = TransportContext(
        endpoint=endpoint,
        body=b'{"a":1}',
        payload={"a": 1},
        headers={"Content-Type": "application/json", "X-Test": "1"},
        timeout_seconds=5,
        media_attachments=attachments,
        media_delivery_mode="http_multipart",
    )
    result = await HttpWebhookTransport().send(ctx)
    assert result.ok is True
    assert "files" in captured
    assert captured["data"]["payload"] == '{"a":1}'
