"""Pluggable outbound transports for data integration (Phase 5)."""

from __future__ import annotations

import hashlib
import hmac
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import httpx

from app.models.integration import IntegrationEndpoint
from app.services.integration_media import MediaAttachment
from app.utils.integration_url_guard import (
    validate_integration_endpoint_url,
    validate_integration_endpoint_url_at_send,
)

_KAFKA_TOPIC_RE = re.compile(r"^[a-zA-Z0-9._-]{1,249}$")
_REGISTRY: dict[str, type[BaseIntegrationTransport]] = {}

ALLOWED_TRANSPORT_TYPES = frozenset({"http_webhook", "kafka_topic"})


def register_transport(name: str):
    def _decorator(cls: type[BaseIntegrationTransport]):
        _REGISTRY[name.strip().lower()] = cls
        return cls

    return _decorator


def normalize_transport_type(value: str | None) -> str:
    tt = (value or "http_webhook").strip().lower()
    if tt not in ALLOWED_TRANSPORT_TYPES:
        raise ValueError(f"Unsupported transport_type: {value!r}")
    return tt


def validate_kafka_topic(topic: str) -> str:
    text = (topic or "").strip()
    if not text or not _KAFKA_TOPIC_RE.match(text):
        raise ValueError("Kafka topic must be 1–249 chars (letters, digits, . _ -)")
    return text


def validate_endpoint_target(transport_type: str, endpoint_url: str) -> str:
    tt = normalize_transport_type(transport_type)
    if tt == "kafka_topic":
        return validate_kafka_topic(endpoint_url)
    return validate_integration_endpoint_url(endpoint_url)


def normalize_transport_config(cfg: dict | None) -> dict | None:
    if not isinstance(cfg, dict) or not cfg:
        return None
    out: dict[str, Any] = {}
    pk = str(cfg.get("partition_key_path") or "").strip()
    if pk:
        out["partition_key_path"] = pk
    return out or None


@dataclass
class TransportContext:
    endpoint: IntegrationEndpoint
    body: bytes
    payload: dict
    headers: dict[str, str]
    timeout_seconds: int
    media_attachments: list[MediaAttachment] | None = None
    media_delivery_mode: str = "url"


@dataclass
class TransportSendResult:
    ok: bool
    response_status: int | None = None
    response_body: str | None = None
    error_detail: str | None = None


class BaseIntegrationTransport(ABC):
    @abstractmethod
    async def send(self, ctx: TransportContext) -> TransportSendResult: ...


def _resolve_path(obj: dict, path: str) -> Any:
    cur = obj
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def resolve_kafka_partition_key(
    payload: dict, transport_config: dict | None
) -> str | None:
    cfg = transport_config if isinstance(transport_config, dict) else {}
    path = str(cfg.get("partition_key_path") or "").strip()
    if not path:
        return None
    value = _resolve_path(payload, path)
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _signature_headers(endpoint: IntegrationEndpoint, body: bytes) -> dict[str, str]:
    """HMAC-SHA256 sign the payload when the endpoint defines a ``signing_secret``
    in ``auth_config``. Stripe-style signed payload (``"{ts}.{body}"``) lets the
    receiver verify authenticity and reject replays. Opt-in — no secret, no
    signature (backward compatible).
    """
    cfg = getattr(endpoint, "auth_config", None)
    secret = cfg.get("signing_secret") if isinstance(cfg, dict) else None
    if not secret:
        return {}
    ts = str(int(time.time()))
    signed_payload = ts.encode() + b"." + body
    digest = hmac.new(str(secret).encode(), signed_payload, hashlib.sha256).hexdigest()
    return {"X-IVAP-Timestamp": ts, "X-IVAP-Signature": f"sha256={digest}"}


@register_transport("http_webhook")
class HttpWebhookTransport(BaseIntegrationTransport):
    async def send(self, ctx: TransportContext) -> TransportSendResult:
        try:
            validate_integration_endpoint_url_at_send(ctx.endpoint.endpoint_url)
            headers = dict(ctx.headers)
            headers.update(_signature_headers(ctx.endpoint, ctx.body))
            mode = (ctx.media_delivery_mode or "url").strip().lower()
            attachments = list(ctx.media_attachments or [])
            async with httpx.AsyncClient(timeout=ctx.timeout_seconds) as client:
                if mode == "http_multipart" and attachments:
                    multipart_headers = {
                        k: v for k, v in headers.items() if k.lower() != "content-type"
                    }
                    files: list[tuple[str, tuple[str, bytes, str]]] = []
                    for att in attachments:
                        with open(att.file_path, "rb") as handle:
                            files.append(
                                (
                                    att.field_name,
                                    (att.filename, handle.read(), att.content_type),
                                )
                            )
                    response = await client.post(
                        ctx.endpoint.endpoint_url,
                        data={"payload": ctx.body.decode("utf-8")},
                        files=files,
                        headers=multipart_headers,
                    )
                else:
                    response = await client.post(
                        ctx.endpoint.endpoint_url,
                        content=ctx.body,
                        headers=headers,
                    )
            ok = response.status_code < 300
            body_snippet = (response.text or "")[:2000]
            return TransportSendResult(
                ok=ok,
                response_status=response.status_code,
                response_body=body_snippet,
                error_detail=None if ok else body_snippet,
            )
        except Exception as exc:
            return TransportSendResult(ok=False, error_detail=str(exc)[:2000])


@register_transport("kafka_topic")
class KafkaTopicTransport(BaseIntegrationTransport):
    async def send(self, ctx: TransportContext) -> TransportSendResult:
        from app.services import kafka_broker

        if not kafka_broker.is_enabled():
            return TransportSendResult(
                ok=False,
                error_detail="Kafka broker disabled (set ENABLE_KAFKA_BROKER=1)",
            )
        topic = ctx.endpoint.endpoint_url
        key = resolve_kafka_partition_key(
            ctx.payload,
            getattr(ctx.endpoint, "transport_config", None),
        )
        ok = await kafka_broker.publish(topic, ctx.payload, key=key)
        if ok:
            return TransportSendResult(
                ok=True,
                response_status=200,
                response_body=f"published to {topic}",
            )
        return TransportSendResult(
            ok=False,
            error_detail=f"Kafka publish failed for topic {topic}",
        )


async def dispatch_transport(ctx: TransportContext) -> TransportSendResult:
    tt = normalize_transport_type(
        getattr(ctx.endpoint, "transport_type", "http_webhook")
    )
    cls = _REGISTRY.get(tt)
    if cls is None:
        return TransportSendResult(ok=False, error_detail=f"Unknown transport: {tt}")
    return await cls().send(ctx)
