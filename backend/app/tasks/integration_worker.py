"""Background outbound sender for integration deliveries."""

from __future__ import annotations

import asyncio
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from uuid import UUID

import httpx
import redis.asyncio as aioredis

from app.models.event import Event
from app.models.integration import IntegrationDelivery, IntegrationEndpoint
from app.services import integration_service
from app.services.redis_service import INTEGRATION_DELIVERY_QUEUE_KEY, RedisService

logger = logging.getLogger(__name__)

INTEGRATION_WORKER_ENABLED = os.environ.get("ENABLE_DATA_INTEGRATION", "1") not in (
    "0",
    "false",
    "",
)


async def _requeue(redis: aioredis.Redis, delivery_id: str, delay_seconds: int) -> None:
    await asyncio.sleep(max(1, delay_seconds))
    await RedisService(redis).enqueue_integration_delivery(delivery_id)


async def _process_delivery(redis: aioredis.Redis, delivery_id: str) -> None:
    from app.db.session import AsyncSessionLocal

    try:
        parsed_id = UUID(delivery_id)
    except ValueError:
        logger.warning("integration_worker: invalid delivery id %r", delivery_id)
        return

    async with AsyncSessionLocal() as db:
        delivery = await db.get(IntegrationDelivery, parsed_id)
        if delivery is None:
            logger.warning("integration_worker: delivery %s not found", delivery_id)
            return
        if delivery.status in {"success", "dead_letter"}:
            return
        endpoint = await db.get(IntegrationEndpoint, delivery.integration_endpoint_id)
        event = await db.get(Event, delivery.event_id)
        if endpoint is None or event is None:
            delivery.status = "dead_letter"
            delivery.error_detail = "Missing endpoint or event"
            await db.commit()
            return
        if not endpoint.enabled:
            delivery.status = "failed"
            delivery.error_detail = "Endpoint disabled"
            await db.commit()
            return

        if delivery.next_retry_at and delivery.next_retry_at > datetime.now(timezone.utc):
            delay = int((delivery.next_retry_at - datetime.now(timezone.utc)).total_seconds())
            await db.commit()
            if delay > 0:
                asyncio.create_task(_requeue(redis, delivery_id, delay))
            return

        delivery.status = "sending"
        delivery.attempt_count = int(delivery.attempt_count or 0) + 1
        await db.commit()

        _canonical, payload = integration_service.build_outbound_payload(event, endpoint)
        body = __import__("json").dumps(payload, separators=(",", ":"), ensure_ascii=False).encode(
            "utf-8"
        )
        headers = {"Content-Type": "application/json", "X-IVAP-Idempotency-Key": str(delivery.idempotency_key or event.id)}
        if isinstance(endpoint.custom_headers, dict):
            for key, value in endpoint.custom_headers.items():
                headers[str(key)] = str(value)
        headers.update(integration_service.build_auth_headers(endpoint, body))
        timeout_seconds = max(1, int(endpoint.timeout_seconds or 10))

        response_status: int | None = None
        response_body: str | None = None
        latency_ms: float | None = None
        error_detail: str | None = None
        ok = False
        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                response = await client.post(endpoint.endpoint_url, content=body, headers=headers)
            response_status = response.status_code
            response_body = (response.text or "")[:2000]
            ok = response.status_code < 300
        except Exception as exc:
            error_detail = str(exc)[:2000]
        finally:
            latency_ms = (time.perf_counter() - t0) * 1000.0

        if ok:
            integration_service.mark_delivery_success(
                delivery,
                latency_ms=latency_ms,
                response_status=response_status,
                payload_preview=payload,
            )
            await db.commit()
            return

        integration_service.mark_delivery_failure(
            delivery,
            response_status=response_status,
            response_body_snippet=response_body,
            error_detail=error_detail or response_body or "Delivery failed",
            latency_ms=latency_ms,
        )
        max_attempts = max(1, int(endpoint.max_attempts or 5))
        if delivery.attempt_count >= max_attempts:
            delivery.status = "dead_letter"
            await db.commit()
            return

        delay = min((int(endpoint.backoff_seconds or 2) * (2 ** max(0, delivery.attempt_count - 1))), 300)
        delivery.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
        delivery.status = "pending"
        await db.commit()
        asyncio.create_task(_requeue(redis, str(delivery.id), delay))


async def _loop(redis: aioredis.Redis) -> None:
    while True:
        try:
            result = await redis.blpop(INTEGRATION_DELIVERY_QUEUE_KEY, timeout=5)
            if result is None:
                continue
            _, raw = result
            delivery_id = raw.decode() if isinstance(raw, bytes) else str(raw)
            await _process_delivery(redis, delivery_id)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("integration_worker loop error")
            await asyncio.sleep(2)


async def start_integration_worker(redis: aioredis.Redis) -> asyncio.Task | None:
    if not INTEGRATION_WORKER_ENABLED:
        logger.info("integration_worker disabled by ENABLE_DATA_INTEGRATION")
        return None
    return asyncio.create_task(_loop(redis), name="integration_worker")
