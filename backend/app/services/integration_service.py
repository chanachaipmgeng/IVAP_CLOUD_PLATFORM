"""Tenant data integration endpoint CRUD + outbound payload helpers."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import time
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException
from app.models.event import Event
from app.models.integration import IntegrationDelivery, IntegrationEndpoint
from app.services import integration_mapper
from app.services.integration_facts import extract_event_facts, facts_match_filter
from app.services.integration_media import (
    normalize_media_delivery_mode,
    validate_media_delivery_for_transport,
)
from app.services.integration_transports import (
    normalize_transport_config,
    normalize_transport_type,
    validate_endpoint_target,
)
from app.utils.credential_crypto import decrypt_credentials, encrypt_credentials

ALLOWED_AUTH_TYPES = {"none", "bearer", "basic", "hmac"}


def data_integration_enabled() -> bool:
    """Runtime gate aligned with ``ENABLE_DATA_INTEGRATION`` / integration worker."""
    return os.environ.get("ENABLE_DATA_INTEGRATION", "1") not in ("0", "false", "")


def _normalize_rate_limit_rps(value: int | None) -> int | None:
    if value is None:
        return None
    return max(1, min(1000, int(value)))


def _normalize_batch_settings(
    *,
    batch_enabled: bool = False,
    batch_max_events: int = 10,
    batch_flush_seconds: int = 5,
) -> tuple[bool, int, int]:
    return (
        bool(batch_enabled),
        max(1, min(100, int(batch_max_events))),
        max(1, min(300, int(batch_flush_seconds))),
    )


def _normalize_auth_type(value: str) -> str:
    auth_type = (value or "none").strip().lower()
    if auth_type not in ALLOWED_AUTH_TYPES:
        raise ValueError(f"Unsupported auth_type: {value!r}")
    return auth_type


def _public_auth_config(auth_type: str, cfg: dict | None) -> dict | None:
    config = cfg if isinstance(cfg, dict) else {}
    kind = _normalize_auth_type(auth_type)
    if kind == "none":
        return None
    if kind == "bearer":
        return {"token_configured": bool(str(config.get("token") or "").strip())}
    if kind == "basic":
        return {
            "username": str(config.get("username") or "").strip() or None,
            "password_configured": bool(str(config.get("password") or "")),
        }
    if kind == "hmac":
        return {"secret_configured": bool(str(config.get("secret") or "").strip())}
    return None


def _encrypted_auth_blob(auth_type: str, cfg: dict | None) -> str | None:
    config = cfg if isinstance(cfg, dict) else {}
    if _normalize_auth_type(auth_type) == "none":
        return None
    return encrypt_credentials(config)


async def enqueue_scheduled_deliveries(
    db: AsyncSession,
    redis_client,
    deliveries: list[IntegrationDelivery],
) -> None:
    """Route deliveries to immediate queue or Redis batch buffer per endpoint."""
    if not deliveries or redis_client is None:
        return
    from app.services.redis_service import RedisService

    redis_svc = RedisService(redis_client)
    endpoint_ids = {d.integration_endpoint_id for d in deliveries}
    result = await db.execute(
        select(IntegrationEndpoint).where(IntegrationEndpoint.id.in_(endpoint_ids))  # noqa: company-id
    )
    by_id = {row.id: row for row in result.scalars()}
    for delivery in deliveries:
        endpoint = by_id.get(delivery.integration_endpoint_id)
        if endpoint is not None and bool(getattr(endpoint, "batch_enabled", False)):
            await redis_svc.stage_integration_batch(str(endpoint.id), str(delivery.id))
        else:
            await redis_svc.enqueue_integration_delivery(str(delivery.id))


async def enqueue_delivery(
    db: AsyncSession,
    redis_client,
    delivery: IntegrationDelivery,
) -> None:
    """Enqueue one delivery — batch buffer or immediate queue per endpoint."""
    if redis_client is None:
        return
    endpoint = await db.get(IntegrationEndpoint, delivery.integration_endpoint_id)
    if endpoint is None:
        return
    from app.services.redis_service import RedisService

    redis_svc = RedisService(redis_client)
    if bool(getattr(endpoint, "batch_enabled", False)):
        await redis_svc.stage_integration_batch(str(endpoint.id), str(delivery.id))
    else:
        await redis_svc.enqueue_integration_delivery(str(delivery.id))


async def list_endpoints(
    db: AsyncSession, company_id: UUID, *, include_disabled: bool = False
) -> list[IntegrationEndpoint]:
    stmt = (
        select(IntegrationEndpoint)
        .where(IntegrationEndpoint.company_id == company_id)
        .order_by(IntegrationEndpoint.created_at.desc())
    )
    if not include_disabled:
        stmt = stmt.where(IntegrationEndpoint.enabled.is_(True))
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_endpoint(
    db: AsyncSession, company_id: UUID, endpoint_id: UUID
) -> IntegrationEndpoint:
    result = await db.execute(
        select(IntegrationEndpoint).where(
            IntegrationEndpoint.id == endpoint_id,
            IntegrationEndpoint.company_id == company_id,
        )
    )
    endpoint = result.scalar_one_or_none()
    if endpoint is None:
        raise NotFoundException(detail="Integration endpoint not found")
    return endpoint


async def create_endpoint(
    db: AsyncSession,
    *,
    company_id: UUID,
    name: str,
    endpoint_url: str,
    enabled: bool = True,
    auth_type: str = "none",
    auth_config: dict | None = None,
    custom_headers: dict | None = None,
    event_filter: dict | None = None,
    mapping_profile: dict | None = None,
    payload_mode: str = "canonical_v1",
    timeout_seconds: int = 10,
    max_attempts: int = 5,
    backoff_seconds: int = 2,
    rate_limit_rps: int | None = None,
    contract_version: str = "1",
    batch_enabled: bool = False,
    batch_max_events: int = 10,
    batch_flush_seconds: int = 5,
    transport_type: str = "http_webhook",
    transport_config: dict | None = None,
    media_delivery_mode: str = "url",
) -> IntegrationEndpoint:
    normalized_transport = normalize_transport_type(transport_type)
    normalized_media = normalize_media_delivery_mode(media_delivery_mode)
    validate_media_delivery_for_transport(
        normalized_transport,
        normalized_media,
        batch_enabled=batch_enabled,
    )
    safe_target = validate_endpoint_target(normalized_transport, endpoint_url)
    normalized_auth_type = _normalize_auth_type(auth_type)
    auth_blob = _encrypted_auth_blob(normalized_auth_type, auth_config)
    public_cfg = _public_auth_config(normalized_auth_type, auth_config)
    batch_on, batch_max, batch_flush = _normalize_batch_settings(
        batch_enabled=batch_enabled,
        batch_max_events=batch_max_events,
        batch_flush_seconds=batch_flush_seconds,
    )
    contract = (contract_version or "1").strip()[:20] or "1"
    endpoint = IntegrationEndpoint(
        id=uuid4(),
        company_id=company_id,
        name=name.strip(),
        endpoint_url=safe_target,
        enabled=enabled,
        auth_type=normalized_auth_type,
        auth_blob=auth_blob,
        auth_config=public_cfg,
        custom_headers=custom_headers if isinstance(custom_headers, dict) else None,
        event_filter=event_filter if isinstance(event_filter, dict) else None,
        mapping_profile=mapping_profile if isinstance(mapping_profile, dict) else None,
        payload_mode=(payload_mode or "canonical_v1").strip().lower(),
        timeout_seconds=max(1, int(timeout_seconds)),
        max_attempts=max(1, min(20, int(max_attempts))),
        backoff_seconds=max(1, min(300, int(backoff_seconds))),
        rate_limit_rps=_normalize_rate_limit_rps(rate_limit_rps),
        contract_version=contract,
        batch_enabled=batch_on,
        batch_max_events=batch_max,
        batch_flush_seconds=batch_flush,
        transport_type=normalized_transport,
        transport_config=normalize_transport_config(transport_config),
        media_delivery_mode=normalized_media,
    )
    db.add(endpoint)
    await db.flush()
    return endpoint


async def update_endpoint(
    db: AsyncSession,
    endpoint: IntegrationEndpoint,
    *,
    name: str | None = None,
    endpoint_url: str | None = None,
    enabled: bool | None = None,
    auth_type: str | None = None,
    auth_config: dict | None = None,
    custom_headers: dict | None = None,
    event_filter: dict | None = None,
    mapping_profile: dict | None = None,
    payload_mode: str | None = None,
    timeout_seconds: int | None = None,
    max_attempts: int | None = None,
    backoff_seconds: int | None = None,
    rate_limit_rps: int | None = None,
    contract_version: str | None = None,
    batch_enabled: bool | None = None,
    batch_max_events: int | None = None,
    batch_flush_seconds: int | None = None,
    transport_type: str | None = None,
    transport_config: dict | None = None,
    media_delivery_mode: str | None = None,
) -> IntegrationEndpoint:
    if name is not None:
        endpoint.name = name.strip()
    if endpoint_url is not None:
        tt = normalize_transport_type(
            transport_type if transport_type is not None else endpoint.transport_type
        )
        endpoint.endpoint_url = validate_endpoint_target(tt, endpoint_url)
    if transport_type is not None:
        endpoint.transport_type = normalize_transport_type(transport_type)
    if transport_config is not None:
        endpoint.transport_config = normalize_transport_config(transport_config)
    if media_delivery_mode is not None:
        endpoint.media_delivery_mode = normalize_media_delivery_mode(
            media_delivery_mode
        )
    if enabled is not None:
        endpoint.enabled = enabled
    if auth_type is not None:
        endpoint.auth_type = _normalize_auth_type(auth_type)
    if auth_config is not None:
        endpoint.auth_blob = _encrypted_auth_blob(endpoint.auth_type, auth_config)
        endpoint.auth_config = _public_auth_config(endpoint.auth_type, auth_config)
    elif auth_type is not None:
        # Preserve existing encrypted config when only auth_type is changed to same secure mode.
        if endpoint.auth_type == "none":
            endpoint.auth_blob = None
            endpoint.auth_config = None
    if custom_headers is not None:
        endpoint.custom_headers = (
            custom_headers if isinstance(custom_headers, dict) else None
        )
    if event_filter is not None:
        endpoint.event_filter = event_filter if isinstance(event_filter, dict) else None
    if mapping_profile is not None:
        endpoint.mapping_profile = (
            mapping_profile if isinstance(mapping_profile, dict) else None
        )
    if payload_mode is not None:
        endpoint.payload_mode = payload_mode.strip().lower()
    if timeout_seconds is not None:
        endpoint.timeout_seconds = max(1, int(timeout_seconds))
    if max_attempts is not None:
        endpoint.max_attempts = max(1, min(20, int(max_attempts)))
    if backoff_seconds is not None:
        endpoint.backoff_seconds = max(1, min(300, int(backoff_seconds)))
    if rate_limit_rps is not None:
        endpoint.rate_limit_rps = _normalize_rate_limit_rps(rate_limit_rps)
    if contract_version is not None:
        endpoint.contract_version = (contract_version or "1").strip()[:20] or "1"
    if (
        batch_enabled is not None
        or batch_max_events is not None
        or batch_flush_seconds is not None
    ):
        batch_on, batch_max, batch_flush = _normalize_batch_settings(
            batch_enabled=endpoint.batch_enabled
            if batch_enabled is None
            else batch_enabled,
            batch_max_events=endpoint.batch_max_events
            if batch_max_events is None
            else batch_max_events,
            batch_flush_seconds=(
                endpoint.batch_flush_seconds
                if batch_flush_seconds is None
                else batch_flush_seconds
            ),
        )
        endpoint.batch_enabled = batch_on
        endpoint.batch_max_events = batch_max
        endpoint.batch_flush_seconds = batch_flush
    validate_media_delivery_for_transport(
        endpoint.transport_type,
        endpoint.media_delivery_mode,
        batch_enabled=bool(endpoint.batch_enabled),
    )
    await db.flush()
    return endpoint


async def delete_endpoint(db: AsyncSession, endpoint: IntegrationEndpoint) -> None:
    await db.delete(endpoint)
    await db.flush()


def endpoint_matches_event(
    endpoint: IntegrationEndpoint,
    *,
    event_type: str,
    severity: str | None,
    pipeline_id: UUID | None = None,
    facts: dict | None = None,
    payload: dict | None = None,
) -> bool:
    filter_cfg = (
        endpoint.event_filter if isinstance(endpoint.event_filter, dict) else {}
    )
    pipelines_raw = filter_cfg.get("pipeline_ids")
    if isinstance(pipelines_raw, list) and pipelines_raw:
        allowed_pipeline_ids = {
            str(v).strip().casefold() for v in pipelines_raw if str(v).strip()
        }
        current_pipeline = str(pipeline_id or "").strip().casefold()
        if allowed_pipeline_ids and current_pipeline not in allowed_pipeline_ids:
            return False
    types_raw = filter_cfg.get("event_types")
    if isinstance(types_raw, list) and types_raw:
        allowed = {str(v).strip().casefold() for v in types_raw if str(v).strip()}
        if allowed and str(event_type).strip().casefold() not in allowed:
            return False
    sev_raw = filter_cfg.get("severities")
    if isinstance(sev_raw, list) and sev_raw:
        allowed_sev = {str(v).strip().casefold() for v in sev_raw if str(v).strip()}
        if (
            allowed_sev
            and str(severity or "info").strip().casefold() not in allowed_sev
        ):
            return False
    needs_facts = (
        str(filter_cfg.get("identity") or "").strip()
        or isinstance(filter_cfg.get("person_ids"), list)
        or filter_cfg.get("min_box_count") is not None
    )
    if needs_facts:
        resolved = facts if isinstance(facts, dict) else extract_event_facts(payload)
        if not facts_match_filter(filter_cfg, resolved):
            return False
    return True


async def schedule_deliveries_for_event(
    db: AsyncSession,
    *,
    event: Event,
) -> list[IntegrationDelivery]:
    if not data_integration_enabled():
        return []
    result = await db.execute(
        select(IntegrationEndpoint).where(
            IntegrationEndpoint.company_id == event.company_id,
            IntegrationEndpoint.enabled.is_(True),
        )
    )
    endpoints = list(result.scalars().all())
    deliveries: list[IntegrationDelivery] = []
    facts = extract_event_facts(getattr(event, "payload", None))
    for endpoint in endpoints:
        if not endpoint_matches_event(
            endpoint,
            event_type=event.event_type,
            severity=getattr(event, "severity", None),
            pipeline_id=getattr(event, "pipeline_id", None),
            facts=facts,
            payload=getattr(event, "payload", None),
        ):
            continue
        delivery = IntegrationDelivery(
            id=uuid4(),
            company_id=event.company_id,
            integration_endpoint_id=endpoint.id,
            event_id=event.id,
            status="pending",
            attempt_count=0,
            idempotency_key=build_idempotency_key(event, endpoint.id),
        )
        db.add(delivery)
        deliveries.append(delivery)
    await db.flush()
    return deliveries


async def get_delivery(
    db: AsyncSession, company_id: UUID, delivery_id: UUID
) -> IntegrationDelivery:
    result = await db.execute(
        select(IntegrationDelivery).where(
            IntegrationDelivery.id == delivery_id,
            IntegrationDelivery.company_id == company_id,
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise NotFoundException(detail="Integration delivery not found")
    return row


async def list_deliveries(
    db: AsyncSession,
    company_id: UUID,
    *,
    endpoint_id: UUID | None = None,
    status: str | None = None,
    limit: int = 100,
) -> list[IntegrationDelivery]:
    stmt = (
        select(IntegrationDelivery)
        .where(IntegrationDelivery.company_id == company_id)
        .order_by(IntegrationDelivery.created_at.desc())
        .limit(limit)
    )
    if endpoint_id is not None:
        stmt = stmt.where(IntegrationDelivery.integration_endpoint_id == endpoint_id)
    if status:
        stmt = stmt.where(IntegrationDelivery.status == status.strip().lower())
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def retry_delivery(
    db: AsyncSession,
    delivery: IntegrationDelivery,
) -> IntegrationDelivery:
    delivery.status = "pending"
    delivery.next_retry_at = None
    delivery.error_detail = None
    delivery.response_body_snippet = None
    delivery.response_status = None
    delivery.latency_ms = None
    delivery.sent_at = None
    # Manual retry starts a fresh retry window.
    delivery.attempt_count = 0
    await db.flush()
    return delivery


def _resolve_outbound_media_url(url: str | None) -> str | None:
    """Turn relative ``/snapshots/`` / ``/clips/`` paths into absolute URLs for webhooks."""
    if not url:
        return None
    text = url.strip()
    if not text:
        return None
    if text.startswith("http://") or text.startswith("https://"):
        return text
    if text.startswith("/"):
        base = os.environ.get("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/")
        return f"{base}{text}"
    return text


def build_canonical_payload(event: Event) -> dict:
    return {
        "schema_version": "canonical_v1",
        "event": {
            "id": str(event.id),
            "type": event.event_type,
            "status": event.status,
            "severity": getattr(event, "severity", "info"),
            "confidence": event.confidence,
            "occurred_at": event.created_at.isoformat() if event.created_at else None,
            "dedup_key": event.dedup_key,
        },
        "context": {
            "company_id": str(event.company_id),
            "pipeline_id": str(event.pipeline_id),
            "camera_id": str(event.camera_id) if event.camera_id else None,
        },
        "media": {
            "snapshot_url": _resolve_outbound_media_url(event.snapshot_url),
            "clip_url": _resolve_outbound_media_url(event.clip_url),
        },
        "payload": event.payload or {},
        "facts": extract_event_facts(event.payload or {}),
    }


def build_outbound_payload(
    event: Event,
    endpoint: IntegrationEndpoint,
    *,
    wrap: bool = True,
) -> tuple[dict, dict]:
    canonical = build_canonical_payload(event)
    sanitized = integration_mapper.sanitize_canonical_payload(
        canonical, endpoint.mapping_profile
    )
    mode = (endpoint.payload_mode or "canonical_v1").strip().lower()
    if mode == "mapped_v1":
        outbound = integration_mapper.apply_mapping_profile(
            sanitized, endpoint.mapping_profile
        )
    else:
        outbound = sanitized
    if wrap:
        outbound = integration_mapper.wrap_outbound_for_mode(outbound, endpoint)
    return canonical, outbound


# Re-export for tests and legacy imports.
apply_mapping_profile = integration_mapper.apply_mapping_profile
resolve_mapping_value = integration_mapper.resolve_mapping_value


async def resolve_preview_event(
    db: AsyncSession, company_id: UUID, event_id: UUID | None = None
) -> Event:
    if event_id is not None:
        result = await db.execute(
            select(Event).where(Event.id == event_id, Event.company_id == company_id)
        )
        row = result.scalar_one_or_none()
        if row is None:
            raise NotFoundException(detail="Event not found")
        return row
    result = await db.execute(
        select(Event)
        .where(Event.company_id == company_id)
        .order_by(Event.created_at.desc())
        .limit(1)
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise NotFoundException(detail="No events available for preview")
    return row


def build_idempotency_key(event: Event, endpoint_id: UUID) -> str:
    """Per-endpoint idempotency key (dedup_key or event id + endpoint)."""
    base = str(event.dedup_key or event.id)
    return f"{base}:{endpoint_id}"


def build_delivery_headers(
    endpoint: IntegrationEndpoint,
    body: bytes,
    *,
    idempotency_key: str | None = None,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "X-IVAP-Idempotency-Key": idempotency_key or "",
    }
    if extra_headers:
        headers.update(extra_headers)
    if isinstance(endpoint.custom_headers, dict):
        for key, value in endpoint.custom_headers.items():
            headers[str(key)] = str(value)
    headers.update(build_auth_headers(endpoint, body))
    return headers


async def send_outbound_delivery(
    endpoint: IntegrationEndpoint,
    *,
    body: bytes,
    payload: dict,
    idempotency_key: str | None,
    timeout_seconds: int | None = None,
    extra_headers: dict[str, str] | None = None,
    media_attachments: list | None = None,
    media_delivery_mode: str | None = None,
) -> tuple[bool, int | None, str | None, str | None, float]:
    """Dispatch outbound payload via the endpoint's configured transport."""
    from app.services.integration_transports import TransportContext, dispatch_transport

    headers = build_delivery_headers(
        endpoint, body, idempotency_key=idempotency_key, extra_headers=extra_headers
    )
    ctx = TransportContext(
        endpoint=endpoint,
        body=body,
        payload=payload,
        headers=headers,
        timeout_seconds=max(1, int(timeout_seconds or endpoint.timeout_seconds or 10)),
        media_attachments=media_attachments,
        media_delivery_mode=media_delivery_mode
        or getattr(endpoint, "media_delivery_mode", "url"),
    )
    t0 = time.perf_counter()
    result = await dispatch_transport(ctx)
    latency_ms = (time.perf_counter() - t0) * 1000.0
    return (
        result.ok,
        result.response_status,
        result.response_body,
        result.error_detail,
        latency_ms,
    )


def build_auth_headers(endpoint: IntegrationEndpoint, body: bytes) -> dict[str, str]:
    headers: dict[str, str] = {}
    cfg = _effective_auth_config(endpoint)
    auth_type = (endpoint.auth_type or "none").strip().lower()
    if auth_type == "bearer":
        token = str(cfg.get("token") or "").strip()
        if token:
            headers["Authorization"] = f"Bearer {token}"
    elif auth_type == "basic":
        user = str(cfg.get("username") or "").strip()
        password = str(cfg.get("password") or "")
        if user:
            encoded = base64.b64encode(f"{user}:{password}".encode()).decode("ascii")
            headers["Authorization"] = f"Basic {encoded}"
    elif auth_type == "hmac":
        secret = str(cfg.get("secret") or "").strip()
        if secret:
            ts = str(int(time.time()))
            nonce = secrets.token_hex(8)
            digest = hashlib.sha256(body).hexdigest()
            signature = hmac.new(
                secret.encode("utf-8"),
                f"{ts}\n{nonce}\n{digest}".encode(),
                hashlib.sha256,
            ).hexdigest()
            headers["X-IVAP-Timestamp"] = ts
            headers["X-IVAP-Nonce"] = nonce
            headers["X-IVAP-Signature"] = signature
    return headers


def _effective_auth_config(endpoint: IntegrationEndpoint) -> dict:
    if endpoint.auth_blob:
        try:
            data = decrypt_credentials(endpoint.auth_blob)
            if isinstance(data, dict):
                return data
        except Exception:
            return {}
    cfg = endpoint.auth_config if isinstance(endpoint.auth_config, dict) else {}
    return cfg


def mark_delivery_success(
    delivery: IntegrationDelivery,
    *,
    latency_ms: float | None,
    response_status: int | None,
    payload_preview: dict | None,
) -> None:
    delivery.status = "success"
    delivery.latency_ms = latency_ms
    delivery.response_status = response_status
    delivery.payload_preview = payload_preview
    delivery.error_detail = None
    delivery.response_body_snippet = None
    delivery.sent_at = datetime.now(UTC)


def mark_delivery_failure(
    delivery: IntegrationDelivery,
    *,
    response_status: int | None,
    response_body_snippet: str | None,
    error_detail: str | None,
    latency_ms: float | None,
) -> None:
    delivery.response_status = response_status
    delivery.response_body_snippet = response_body_snippet
    delivery.error_detail = error_detail
    delivery.latency_ms = latency_ms
    delivery.status = "failed"
