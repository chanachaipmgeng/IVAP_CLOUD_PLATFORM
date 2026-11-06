"""Ingest dedupe + DLQ envelope helpers for the API event consumer."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import redis.asyncio as aioredis

logger = logging.getLogger(__name__)

INGEST_DEDUPE_PREFIX = "ai_vision:event_ingest:"
INGEST_DEDUPE_TTL_SECONDS = 86400
INGEST_INFLIGHT_TTL_SECONDS = 300
INGEST_STATUS_PROCESSING = b"processing"
INGEST_STATUS_DONE = b"done"
EVENTS_DLQ_KEY = "ai_vision:events_dlq"


def _dlq_envelope(raw_payload: str, fail_count: int) -> str:
    return json.dumps({"raw": raw_payload, "n": fail_count}, separators=(",", ":"))


def _ingest_dedupe_key(ingest_id: str) -> str:
    return f"{INGEST_DEDUPE_PREFIX}{ingest_id}"


def _ingest_status_is_done(value: bytes | str | None) -> bool:
    if value is None:
        return False
    if isinstance(value, bytes):
        return value in (INGEST_STATUS_DONE, b"1")
    return value in ("done", "1")


def _ingest_status_is_processing(value: bytes | str | None) -> bool:
    if value is None:
        return False
    if isinstance(value, bytes):
        return value == INGEST_STATUS_PROCESSING
    return value == "processing"


async def _release_ingest_slot(
    redis_client: aioredis.Redis | None,
    ingest_id: str | None,
) -> None:
    if not ingest_id or redis_client is None:
        return
    try:
        await redis_client.delete(_ingest_dedupe_key(str(ingest_id)))
    except Exception:
        logger.exception(
            "Failed to release ingest dedupe slot for ingest_id=%s", ingest_id
        )


async def _mark_ingest_complete(
    redis_client: aioredis.Redis | None,
    ingest_id: str | None,
) -> None:
    if not ingest_id or redis_client is None:
        return
    try:
        await redis_client.set(
            _ingest_dedupe_key(str(ingest_id)),
            INGEST_STATUS_DONE,
            ex=INGEST_DEDUPE_TTL_SECONDS,
        )
    except Exception:
        logger.exception("Failed to mark ingest complete for ingest_id=%s", ingest_id)


async def _prepare_ingest_persist(
    redis_client: aioredis.Redis | None,
    event_data: dict[str, Any],
    *,
    skip_dedupe: bool = False,
) -> bool:
    """Return True when this consumer should persist/notify.

    Dedupe keys use ``processing`` while in-flight and ``done`` after a successful
    commit so DLQ retries and the peer consumer can recover when the first writer
    fails. Only skip when the key is already ``done`` (or legacy ``1``).
    """
    ingest_id = event_data.get("ingest_id")
    if skip_dedupe or not ingest_id or redis_client is None:
        return True

    key = _ingest_dedupe_key(str(ingest_id))
    try:
        claimed = await redis_client.set(
            key,
            INGEST_STATUS_PROCESSING,
            nx=True,
            ex=INGEST_INFLIGHT_TTL_SECONDS,
        )
        if claimed:
            return True

        for _ in range(20):
            value = await redis_client.get(key)
            if _ingest_status_is_done(value):
                return False
            if value is None:
                if await redis_client.set(
                    key,
                    INGEST_STATUS_PROCESSING,
                    nx=True,
                    ex=INGEST_INFLIGHT_TTL_SECONDS,
                ):
                    return True
                continue
            await asyncio.sleep(0.05)

        # Another consumer still holds the in-flight slot — skip rather than
        # double-insert (Redis + Kafka paths often arrive within ~1s).
        value = await redis_client.get(key)
        if _ingest_status_is_processing(value):
            return False
        if value is None:
            claimed = await redis_client.set(
                key,
                INGEST_STATUS_PROCESSING,
                nx=True,
                ex=INGEST_INFLIGHT_TTL_SECONDS,
            )
            return bool(claimed)
        return not _ingest_status_is_done(value)
    except Exception:
        logger.exception("Ingest dedupe check failed for ingest_id=%s", ingest_id)
        return True


async def _push_dlq(
    redis_client: aioredis.Redis, raw_payload: str, fail_count: int = 0
) -> None:
    try:
        await redis_client.lpush(EVENTS_DLQ_KEY, _dlq_envelope(raw_payload, fail_count))
    except Exception:
        logger.exception("Failed to push event to DLQ")
