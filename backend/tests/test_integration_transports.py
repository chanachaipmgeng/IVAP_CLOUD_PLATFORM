"""Tests for integration transport registry (Phase 5)."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.services.integration_transports import (
    HttpWebhookTransport,
    KafkaTopicTransport,
    TransportContext,
    normalize_transport_type,
    resolve_kafka_partition_key,
    validate_endpoint_target,
    validate_kafka_topic,
)


def test_normalize_transport_type_defaults_http():
    assert normalize_transport_type(None) == "http_webhook"


def test_validate_kafka_topic_accepts_dotted_name():
    assert validate_kafka_topic("partner.events.v1") == "partner.events.v1"


def test_validate_kafka_topic_rejects_invalid():
    with pytest.raises(ValueError):
        validate_kafka_topic("bad topic!")


def test_validate_endpoint_target_http_still_uses_url_guard():
    with pytest.raises(ValueError):
        validate_endpoint_target("http_webhook", "http://127.0.0.1/hook")


def test_resolve_kafka_partition_key_from_payload():
    payload = {"event": {"id": "evt-99"}}
    key = resolve_kafka_partition_key(payload, {"partition_key_path": "event.id"})
    assert key == "evt-99"


@pytest.mark.asyncio
async def test_kafka_transport_publish_success():
    endpoint = SimpleNamespace(
        transport_type="kafka_topic",
        endpoint_url="partner.outbound",
        transport_config={"partition_key_path": "event.id"},
    )
    ctx = TransportContext(
        endpoint=endpoint,
        body=b"{}",
        payload={"event": {"id": "1"}},
        headers={},
        timeout_seconds=10,
    )
    with patch("app.services.kafka_broker.is_enabled", return_value=True):
        with patch(
            "app.services.kafka_broker.publish",
            new=AsyncMock(return_value=True),
        ) as publish:
            result = await KafkaTopicTransport().send(ctx)
    assert result.ok is True
    publish.assert_awaited_once_with("partner.outbound", ctx.payload, key="1")


@pytest.mark.asyncio
async def test_kafka_transport_disabled_broker():
    endpoint = SimpleNamespace(
        transport_type="kafka_topic",
        endpoint_url="partner.outbound",
        transport_config=None,
    )
    ctx = TransportContext(
        endpoint=endpoint,
        body=b"{}",
        payload={"event": {"id": "1"}},
        headers={},
        timeout_seconds=10,
    )
    with patch("app.services.kafka_broker.is_enabled", return_value=False):
        result = await KafkaTopicTransport().send(ctx)
    assert result.ok is False
    assert "disabled" in (result.error_detail or "").lower()


@pytest.mark.asyncio
async def test_http_transport_success():
    endpoint = SimpleNamespace(
        transport_type="http_webhook",
        endpoint_url="https://example.com/hook",
    )
    ctx = TransportContext(
        endpoint=endpoint,
        body=b'{"a":1}',
        payload={"a": 1},
        headers={"Content-Type": "application/json"},
        timeout_seconds=5,
    )
    mock_response = SimpleNamespace(status_code=202, text="accepted")
    with patch(
        "app.services.integration_transports.validate_integration_endpoint_url_at_send"
    ):
        with patch("httpx.AsyncClient") as client_cls:
            client = AsyncMock()
            client.__aenter__.return_value = client
            client.__aexit__.return_value = None
            client.post = AsyncMock(return_value=mock_response)
            client_cls.return_value = client
            result = await HttpWebhookTransport().send(ctx)
    assert result.ok is True
    assert result.response_status == 202
