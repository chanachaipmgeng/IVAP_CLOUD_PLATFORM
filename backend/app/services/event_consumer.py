import asyncio
import contextlib
import json
import logging
import os
import socket
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

import redis.asyncio as aioredis
from prometheus_client import Counter, Gauge, Histogram

from app.db.session import AsyncSessionLocal
from app.models.vision import Pipeline
from app.schemas.event_envelope import validate_event_envelope
from app.schemas.event_schema import EventCreate
from app.services.event_service import create_event
from app.services.integration_service import (
    enqueue_scheduled_deliveries,
    schedule_deliveries_for_event,
)
from app.services.notification_service import notify_event

logger = logging.getLogger(__name__)

EVENT_CHANNEL = "ai_vision:events"
EVENTS_STREAM_KEY = "ai_vision:events_stream"
EVENTS_STREAM_GROUP = "event_consumers"
EVENTS_DLQ_KEY = "ai_vision:events_dlq"
EVENTS_DLQ_DEAD_KEY = "ai_vision:events_dlq_dead"
INGEST_DEDUPE_PREFIX = "ai_vision:event_ingest:"
INGEST_DEDUPE_TTL_SECONDS = 86400
INGEST_INFLIGHT_TTL_SECONDS = 300
INGEST_STATUS_PROCESSING = b"processing"
INGEST_STATUS_DONE = b"done"
MAX_DLQ_ATTEMPTS = 10
# Keep the receive loop snappy — flush on size or age (was 1.0s).
EVENT_BATCH_MAX_SIZE = 100
EVENT_BATCH_MAX_AGE_SEC = 0.25
# Reclaim pending entries left by a crashed API replica (XAUTOCLAIM).
EVENT_CLAIM_INTERVAL_SEC = float(os.environ.get("EVENT_CLAIM_INTERVAL_SEC", "60"))
EVENT_CLAIM_MIN_IDLE_MS = int(os.environ.get("EVENT_CLAIM_MIN_IDLE_MS", "120000"))
EVENT_CLAIM_COUNT = int(os.environ.get("EVENT_CLAIM_COUNT", "100"))

# End-to-end event latency: time from detection at the worker (event payload
# ``timestamp``) to delivery on the API — i.e. the moment the API has persisted
# the event and pushed it to WebSocket clients / notification channels. Measured
# on the live consume paths only (Redis pub/sub + Kafka batch); DLQ replays are
# excluded so their stale timestamps don't pollute the histogram.
# Registered on the default Prometheus registry → exposed on the API /metrics.
events_stream_length = Gauge(
    "ai_vision_events_stream_length",
    "XLEN of ai_vision:events_stream (approx backlog of untrimmed entries)",
)
events_stream_pending = Gauge(
    "ai_vision_events_stream_pending",
    "Total pending (unacked) entries in the event_consumers group",
)
consumer_restarts_total = Counter(
    "ai_vision_consumer_restarts_total",
    "Background event consumer restarts after Redis wait or unexpected exit",
    ["consumer"],
)
event_e2e_latency = Histogram(
    "ai_vision_event_e2e_latency_seconds",
    "Event detection (worker) → API delivery latency",
    ["event_type"],
    buckets=[0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0],
)

# Above this, treat the sample as a backlog/replay artefact rather than a
# representative live-delivery latency and drop it.
_E2E_LATENCY_SANITY_CAP_SECONDS = 3600.0


def _observe_e2e_latency(event_data: dict[str, Any], event_type: str) -> None:
    """Record detection→delivery latency from the payload ``timestamp``.

    No-ops on a missing/unparseable timestamp, negative deltas (clock skew), or
    values past the sanity cap (backlog), so the metric only reflects real
    live-path latency."""
    ts = event_data.get("timestamp")
    if not ts:
        return
    try:
        t0 = datetime.fromisoformat(str(ts))
    except (ValueError, TypeError):
        return
    if t0.tzinfo is None:
        t0 = t0.replace(tzinfo=UTC)
    delta = (datetime.now(UTC) - t0).total_seconds()
    if delta < 0 or delta > _E2E_LATENCY_SANITY_CAP_SECONDS:
        return
    event_e2e_latency.labels(event_type=event_type or "detection").observe(delta)


def _optional_uuid(raw: object) -> UUID | None:
    if not raw:
        return None
    try:
        return UUID(str(raw))
    except (ValueError, TypeError):
        return None


def _event_trace_kwargs(
    event_data: dict[str, Any],
    pipeline: Pipeline | None,
) -> dict[str, Any]:
    ai_ver = event_data.get("ai_model_version_id")
    if not ai_ver and pipeline is not None and pipeline.active_ai_model_version_id:
        ai_ver = pipeline.active_ai_model_version_id
    sla_raw = event_data.get("sla_due_at")
    sla_due_at = None
    if isinstance(sla_raw, datetime):
        sla_due_at = sla_raw
    elif sla_raw:
        try:
            sla_due_at = datetime.fromisoformat(str(sla_raw).replace("Z", "+00:00"))
        except ValueError:
            sla_due_at = None
    return {
        "ai_model_version_id": _optional_uuid(ai_ver),
        "dedup_key": event_data.get("dedup_key"),
        "severity": str(event_data.get("severity") or "info")[:20],
        "assigned_to": _optional_uuid(event_data.get("assigned_to")),
        "sla_due_at": sla_due_at,
    }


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


async def _try_persist_and_notify(
    payload_str: str,
    redis_client: aioredis.Redis | None = None,
    *,
    skip_dedupe: bool = False,
    measure_latency: bool = True,
) -> Literal["skip", "ok", "fail"]:
    """Parse Redis payload, persist + notify. ``fail`` = DB persist ล้มเหลว (ควร DLQ)."""
    try:
        event_data: dict[str, Any] = json.loads(payload_str)
    except json.JSONDecodeError:
        logger.warning("Invalid JSON in event payload (DLQ or channel)")
        return "skip"

    ok, schema_err = validate_event_envelope(event_data)
    if not ok:
        logger.warning(
            "Event envelope failed schema validation (%s) — skipping", schema_err
        )
        return "skip"

    ingest_id = event_data.get("ingest_id")
    if not await _prepare_ingest_persist(
        redis_client, event_data, skip_dedupe=skip_dedupe
    ):
        return "ok"

    pipeline_id = event_data.get("pipeline_id")
    company_id = event_data.get("company_id")
    event_type = event_data.get("event_type", "detection")
    cam_raw = event_data.get("camera_id")

    if not pipeline_id or not company_id:
        logger.warning("Event missing pipeline_id or company_id, skipping")
        return "skip"

    if isinstance(event_type, str) and event_type.startswith("PIPELINE_"):
        return "skip"

    camera_id = None
    if cam_raw:
        try:
            camera_id = UUID(str(cam_raw))
        except (ValueError, TypeError):
            logger.warning("Invalid camera_id in event payload, ignoring")

    async with AsyncSessionLocal() as db:
        try:
            pl = await db.get(Pipeline, UUID(str(pipeline_id)))
            trace = _event_trace_kwargs(event_data, pl)
            event_create = EventCreate(
                pipeline_id=UUID(pipeline_id),
                company_id=UUID(company_id),
                camera_id=camera_id,
                event_type=event_type,
                payload=event_data.get("payload"),
                snapshot_url=event_data.get("snapshot_url"),
                clip_url=event_data.get("clip_url"),
                confidence=event_data.get("confidence"),
                **trace,
            )
            saved_event = await create_event(db, event_create)
            await db.commit()
            logger.info(
                "Event persisted: id=%s type=%s pipeline=%s",
                saved_event.id,
                event_type,
                pipeline_id,
            )
        except Exception:
            await db.rollback()
            logger.exception("Failed to persist event")
            await _release_ingest_slot(redis_client, ingest_id)
            return "fail"

        try:
            pipeline_notify = None
            if pl and pl.ai_config and isinstance(pl.ai_config, dict):
                n = pl.ai_config.get("notify")
                if isinstance(n, dict):
                    pipeline_notify = n
            await notify_event(
                db,
                UUID(company_id),
                event_type,
                event_data,
                pipeline_notify=pipeline_notify,
                event_id=saved_event.id,
            )
            # Phase 1–2 data integration: enqueue outbound delivery jobs per endpoint.
            scheduled = await schedule_deliveries_for_event(db, event=saved_event)
            await enqueue_scheduled_deliveries(db, redis_client, scheduled)
            await db.commit()
            if measure_latency:
                _observe_e2e_latency(event_data, event_type)
        except Exception:
            logger.exception("Failed to send notification for event")

    await _mark_ingest_complete(redis_client, ingest_id)
    return "ok"


async def _try_persist_and_notify_batch(
    payload_strs: list[str], redis_client: aioredis.Redis
) -> None:
    valid_events = []
    failed_payloads = []

    for raw in payload_strs:
        try:
            event_data = json.loads(raw)
            pipeline_id = event_data.get("pipeline_id")
            company_id = event_data.get("company_id")
            event_type = event_data.get("event_type", "detection")
            cam_raw = event_data.get("camera_id")

            if not pipeline_id or not company_id:
                continue

            if isinstance(event_type, str) and event_type.startswith("PIPELINE_"):
                continue

            if not await _prepare_ingest_persist(redis_client, event_data):
                continue

            camera_id = None
            if cam_raw:
                try:
                    camera_id = UUID(str(cam_raw))
                except (ValueError, TypeError):
                    pass

            event_create = EventCreate(
                pipeline_id=UUID(pipeline_id),
                company_id=UUID(company_id),
                camera_id=camera_id,
                event_type=event_type,
                payload=event_data.get("payload"),
                snapshot_url=event_data.get("snapshot_url"),
                clip_url=event_data.get("clip_url"),
                confidence=event_data.get("confidence"),
            )
            valid_events.append((raw, event_data, event_create))
        except Exception:
            failed_payloads.append(raw)

    if not valid_events:
        for f in failed_payloads:
            await _push_dlq(redis_client, f, 0)
        return

    from sqlalchemy import select

    from app.services.event_service import create_events_bulk

    async with AsyncSessionLocal() as db:
        try:
            pipe_ids = list({e[2].pipeline_id for e in valid_events})
            stmt = select(Pipeline).where(Pipeline.id.in_(pipe_ids))
            pipelines = {p.id: p for p in (await db.execute(stmt)).scalars().all()}
            creates: list[EventCreate] = []
            for _raw, event_data, ec in valid_events:
                pl = pipelines.get(ec.pipeline_id)
                trace = _event_trace_kwargs(event_data, pl)
                creates.append(
                    EventCreate(
                        pipeline_id=ec.pipeline_id,
                        company_id=ec.company_id,
                        camera_id=ec.camera_id,
                        event_type=ec.event_type,
                        payload=ec.payload,
                        snapshot_url=ec.snapshot_url,
                        clip_url=ec.clip_url,
                        confidence=ec.confidence,
                        **trace,
                    )
                )
            saved_events = await create_events_bulk(db, creates)
            await db.commit()
            logger.info("Bulk persisted %d events", len(saved_events))

            pipe_configs = {
                pid: (p.ai_config if p else None) for pid, p in pipelines.items()
            }

            for (_raw, event_data, event_create), saved_event in zip(
                valid_events, saved_events, strict=True
            ):
                try:
                    ai_config = pipe_configs.get(event_create.pipeline_id)
                    pipeline_notify = None
                    if ai_config and isinstance(ai_config, dict):
                        n = ai_config.get("notify")
                        if isinstance(n, dict):
                            pipeline_notify = n
                    await notify_event(
                        db,
                        event_create.company_id,
                        event_create.event_type,
                        event_data,
                        pipeline_notify=pipeline_notify,
                        event_id=saved_event.id,
                    )
                    scheduled = await schedule_deliveries_for_event(
                        db, event=saved_event
                    )
                    await enqueue_scheduled_deliveries(db, redis_client, scheduled)
                    _observe_e2e_latency(event_data, event_create.event_type)
                except Exception:
                    logger.exception("Failed to send notification for event in bulk")
            await db.commit()
        except Exception:
            await db.rollback()
            logger.exception("Failed to persist bulk events")
            for _raw, event_data, _ in valid_events:
                await _release_ingest_slot(redis_client, event_data.get("ingest_id"))
            for raw, _, _ in valid_events:
                await _push_dlq(redis_client, raw, 0)
            for f in failed_payloads:
                await _push_dlq(redis_client, f, 0)
            return

    for _raw, event_data, _ in valid_events:
        await _mark_ingest_complete(redis_client, event_data.get("ingest_id"))

    for f in failed_payloads:
        await _push_dlq(redis_client, f, 0)


async def _flush_event_batch(
    batch: list[str],
    redis_client: aioredis.Redis,
    *,
    persist: bool,
) -> None:
    if not batch:
        return
    if persist:
        await _try_persist_and_notify_batch(list(batch), redis_client)
    batch.clear()


async def _ensure_events_stream_group(redis_client: aioredis.Redis) -> None:
    try:
        await redis_client.xgroup_create(
            EVENTS_STREAM_KEY,
            EVENTS_STREAM_GROUP,
            id="0",
            mkstream=True,
        )
        logger.info(
            "Created Redis stream consumer group %s on %s",
            EVENTS_STREAM_GROUP,
            EVENTS_STREAM_KEY,
        )
    except Exception as exc:
        # BUSYGROUP = already exists — expected on restart.
        if "BUSYGROUP" not in str(exc).upper():
            logger.exception("Failed to create events stream group")


def _payload_from_stream_fields(fields: Any) -> str | None:
    if not isinstance(fields, dict):
        return None
    raw = fields.get(b"payload", fields.get("payload"))
    if raw is None:
        return None
    return raw.decode() if isinstance(raw, bytes) else str(raw)


async def _refresh_stream_gauges(redis_client: aioredis.Redis) -> None:
    try:
        length = await redis_client.xlen(EVENTS_STREAM_KEY)
        events_stream_length.set(float(length or 0))
    except Exception:
        logger.debug("XLEN gauge refresh failed", exc_info=True)
    try:
        # redis-py: xpending(name, groupname) → summary [pending, min, max, consumers]
        summary = await redis_client.xpending(EVENTS_STREAM_KEY, EVENTS_STREAM_GROUP)
        pending = 0
        if isinstance(summary, (list, tuple)) and summary:
            pending = int(summary[0] or 0)
        elif isinstance(summary, dict):
            pending = int(summary.get("pending", 0) or 0)
        events_stream_pending.set(float(pending))
    except Exception:
        logger.debug("XPENDING gauge refresh failed", exc_info=True)


async def consume_events(redis_client: aioredis.Redis) -> None:
    """Persist detection events from Redis Stream (at-least-once).

    Live ``/ws/events`` clients still subscribe to the pub/sub channel directly;
    the worker XADDs *and* PUBLISHes. A dedicated reader task never blocks on DB
    flush so stream messages are not dropped under load. A claimer task runs
    XAUTOCLAIM so pending entries from a crashed replica are not lost forever.
    """
    await _ensure_events_stream_group(redis_client)
    consumer_name = f"api-{socket.gethostname()}-{os.getpid()}"
    logger.info(
        "Event consumer started on stream=%s group=%s consumer=%s "
        "(batch age≤%.2fs claim_idle=%dms)",
        EVENTS_STREAM_KEY,
        EVENTS_STREAM_GROUP,
        consumer_name,
        EVENT_BATCH_MAX_AGE_SEC,
        EVENT_CLAIM_MIN_IDLE_MS,
    )

    # (stream_id, payload_str)
    inbox: asyncio.Queue[tuple[str, str]] = asyncio.Queue(maxsize=2_000)

    async def _enqueue_stream_messages(messages: list) -> None:
        for msg_id, fields in messages:
            sid = msg_id.decode() if isinstance(msg_id, bytes) else str(msg_id)
            payload_str = _payload_from_stream_fields(fields)
            if payload_str is None:
                with contextlib.suppress(Exception):
                    await redis_client.xack(EVENTS_STREAM_KEY, EVENTS_STREAM_GROUP, sid)
                continue
            await inbox.put((sid, payload_str))

    async def _reader() -> None:
        while True:
            try:
                rows = await redis_client.xreadgroup(
                    groupname=EVENTS_STREAM_GROUP,
                    consumername=consumer_name,
                    streams={EVENTS_STREAM_KEY: ">"},
                    count=50,
                    block=500,
                )
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("XREADGROUP failed — retrying")
                await asyncio.sleep(1)
                continue
            if not rows:
                continue
            for _stream, messages in rows:
                await _enqueue_stream_messages(messages)

    async def _claimer() -> None:
        """Reclaim idle pending entries + refresh backlog gauges."""
        # Start cursor for XAUTOCLAIM (redis-py returns next_start_id).
        start_id = "0-0"
        while True:
            try:
                await asyncio.sleep(EVENT_CLAIM_INTERVAL_SEC)
                try:
                    result = await redis_client.xautoclaim(
                        name=EVENTS_STREAM_KEY,
                        groupname=EVENTS_STREAM_GROUP,
                        consumername=consumer_name,
                        min_idle_time=EVENT_CLAIM_MIN_IDLE_MS,
                        start_id=start_id,
                        count=EVENT_CLAIM_COUNT,
                    )
                except TypeError:
                    # Older redis-py kwargs naming
                    result = await redis_client.xautoclaim(
                        EVENTS_STREAM_KEY,
                        EVENTS_STREAM_GROUP,
                        consumer_name,
                        EVENT_CLAIM_MIN_IDLE_MS,
                        start_id,
                        count=EVENT_CLAIM_COUNT,
                    )
                messages: list = []
                if isinstance(result, (list, tuple)):
                    if len(result) >= 2 and isinstance(result[1], list):
                        next_id = result[0]
                        messages = result[1]
                        if next_id is not None:
                            start_id = (
                                next_id.decode()
                                if isinstance(next_id, bytes)
                                else str(next_id)
                            )
                    elif result and isinstance(result[0], (list, tuple)):
                        messages = list(result)
                if messages:
                    logger.info(
                        "XAUTOCLAIM reclaimed %d pending event(s)", len(messages)
                    )
                    await _enqueue_stream_messages(messages)
                await _refresh_stream_gauges(redis_client)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("XAUTOCLAIM failed — retrying next interval")
                with contextlib.suppress(Exception):
                    await _refresh_stream_gauges(redis_client)

    async def _flusher() -> None:
        batch_payloads: list[str] = []
        batch_ids: list[str] = []
        last_flush = time.monotonic()
        try:
            while True:
                timeout = max(
                    0.05,
                    EVENT_BATCH_MAX_AGE_SEC - (time.monotonic() - last_flush),
                )
                try:
                    item = await asyncio.wait_for(inbox.get(), timeout=timeout)
                except TimeoutError:
                    item = None

                if item is not None:
                    sid, payload_str = item
                    batch_ids.append(sid)
                    batch_payloads.append(payload_str)

                now = time.monotonic()
                should_flush = bool(batch_payloads) and (
                    len(batch_payloads) >= EVENT_BATCH_MAX_SIZE
                    or now - last_flush >= EVENT_BATCH_MAX_AGE_SEC
                    or item is None
                )
                if not should_flush:
                    continue

                try:
                    await _try_persist_and_notify_batch(
                        list(batch_payloads), redis_client
                    )
                except Exception:
                    logger.exception("Stream event batch persist failed")
                    for raw in batch_payloads:
                        await _push_dlq(redis_client, raw, 0)
                else:
                    if batch_ids:
                        try:
                            await redis_client.xack(
                                EVENTS_STREAM_KEY, EVENTS_STREAM_GROUP, *batch_ids
                            )
                        except Exception:
                            logger.exception(
                                "XACK failed for %d messages", len(batch_ids)
                            )
                batch_payloads.clear()
                batch_ids.clear()
                last_flush = time.monotonic()
        except asyncio.CancelledError:
            if batch_payloads:
                with contextlib.suppress(Exception):
                    await _try_persist_and_notify_batch(
                        list(batch_payloads), redis_client
                    )
                with contextlib.suppress(Exception):
                    if batch_ids:
                        await redis_client.xack(
                            EVENTS_STREAM_KEY, EVENTS_STREAM_GROUP, *batch_ids
                        )
            raise

    reader_task = asyncio.create_task(_reader(), name="event-stream-reader")
    flusher_task = asyncio.create_task(_flusher(), name="event-stream-flusher")
    claimer_task = asyncio.create_task(_claimer(), name="event-stream-claimer")
    try:
        await asyncio.gather(reader_task, flusher_task, claimer_task)
    except asyncio.CancelledError:
        logger.info("Event consumer cancelled")
        reader_task.cancel()
        flusher_task.cancel()
        claimer_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await reader_task
        with contextlib.suppress(asyncio.CancelledError):
            await flusher_task
        with contextlib.suppress(asyncio.CancelledError):
            await claimer_task
        raise
    finally:
        logger.info("Event consumer stopped")


async def consume_events_dlq(redis_client: aioredis.Redis) -> None:
    """ดึงจาก DLQ แล้ว retry — exponential backoff ก่อนใส่กลับคิวเมื่อยังล้มเหลว."""
    logger.info("Event DLQ processor started (key=%s)", EVENTS_DLQ_KEY)
    try:
        while True:
            try:
                item = await redis_client.brpop(EVENTS_DLQ_KEY, timeout=5)
                if item is None:
                    continue
                _key, raw = item
                raw_s = raw.decode() if isinstance(raw, bytes) else raw
                try:
                    env = json.loads(raw_s)
                    payload_str = env["raw"]
                    n = int(env.get("n", 0))
                except (json.JSONDecodeError, KeyError, TypeError):
                    logger.warning("Malformed DLQ envelope, dropping")
                    continue

                outcome = await _try_persist_and_notify(
                    payload_str, redis_client, skip_dedupe=True, measure_latency=False
                )
                if outcome == "ok":
                    continue
                if outcome == "skip":
                    continue

                if n + 1 >= MAX_DLQ_ATTEMPTS:
                    try:
                        await redis_client.lpush(EVENTS_DLQ_DEAD_KEY, raw_s)
                    except Exception:
                        logger.exception("Failed to push to dead-letter list")
                    logger.error(
                        "Event abandoned after %s DLQ attempts (pipeline payload truncated)",
                        MAX_DLQ_ATTEMPTS,
                    )
                    continue

                delay = min(2 ** min(n, 6), 60)
                await asyncio.sleep(delay)
                await _push_dlq(redis_client, payload_str, n + 1)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("DLQ iteration error")
                await asyncio.sleep(1)
    except asyncio.CancelledError:
        logger.info("Event DLQ processor cancelled")
        # Swallowing this makes the supervisor restart us, and shutdown never ends.
        raise


async def _wait_for_redis(
    redis_client: aioredis.Redis,
    *,
    label: str,
    initial_delay: float = 1.0,
    max_delay: float = 30.0,
) -> None:
    """Block until Redis answers PING (exponential backoff)."""
    delay = initial_delay
    while True:
        try:
            await redis_client.ping()
            return
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.warning(
                "Redis unavailable for %s — retry in %.1fs",
                label,
                delay,
            )
            await asyncio.sleep(delay)
            delay = min(delay * 2, max_delay)


async def _run_supervised_consumer(
    name: str,
    run: Callable[[], Awaitable[None]],
    redis_client: aioredis.Redis,
    *,
    initial_delay: float = 1.0,
    max_delay: float = 30.0,
) -> None:
    """Keep ``run()`` alive across Redis outages and unexpected exits.

    Increments ``ai_vision_consumer_restarts_total{consumer}`` every time the
    loop restarts after a wait/crash (not on the first successful start).
    """
    delay = initial_delay
    started_once = False
    while True:
        try:
            await _wait_for_redis(redis_client, label=name)
            if started_once:
                consumer_restarts_total.labels(consumer=name).inc()
                logger.info("Restarting supervised consumer %s", name)
            started_once = True
            delay = initial_delay
            await run()
            logger.warning("Consumer %s returned unexpectedly — restarting", name)
            consumer_restarts_total.labels(consumer=name).inc()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception(
                "Consumer %s crashed — restarting in %.1fs",
                name,
                delay,
            )
            consumer_restarts_total.labels(consumer=name).inc()
        await asyncio.sleep(delay)
        delay = min(delay * 2, max_delay)


async def start_event_background_tasks(
    redis_client: aioredis.Redis,
) -> tuple[asyncio.Task, asyncio.Task]:
    """Stream consumer + DLQ retry — supervised with Redis backoff + restart metric."""
    t1 = asyncio.create_task(
        _run_supervised_consumer(
            "event",
            lambda: consume_events(redis_client),
            redis_client,
        ),
        name="event-consumer",
    )
    t2 = asyncio.create_task(
        _run_supervised_consumer(
            "dlq",
            lambda: consume_events_dlq(redis_client),
            redis_client,
        ),
        name="event-dlq",
    )
    return t1, t2


async def start_event_consumer(redis_client: aioredis.Redis) -> asyncio.Task:
    """Backward-compatible: supervised stream consumer (ชื่อเดิมในเทสบางตัว)."""
    return asyncio.create_task(
        _run_supervised_consumer(
            "event",
            lambda: consume_events(redis_client),
            redis_client,
        ),
        name="event-consumer",
    )


# ── Phase 5 plan: Kafka consumer (feature-flagged) ──
#
# เมื่อ ENABLE_KAFKA_BROKER=1 — Redis + Kafka consumers อาจ persist คู่กัน;
# ``ingest_id`` + Redis dedupe (processing/done) กันซ้ำ; ปล่อยคีย์เมื่อ persist ล้มเหลว
# เพื่อให้ DLQ retry ได้ (Redis เป็น fallback เมื่อ Kafka publish ล้มเหลว)


async def consume_events_kafka() -> None:
    """ฟัง topic Kafka ``ai_vision.events`` (KAFKA_TOPIC_EVENTS) แล้ว persist เหมือน Redis path.

    ใช้ AIOKafkaConsumer + manual commit (at-least-once) — caller ใน lifespan
    จะคุม cancel.
    """
    from app.services import kafka_broker

    if not kafka_broker.is_enabled():
        logger.debug("Kafka broker disabled — skip Kafka event consumer")
        return
    try:
        from aiokafka import AIOKafkaConsumer  # type: ignore
    except Exception:
        logger.info("aiokafka not installed — skip Kafka event consumer")
        return

    consumer = AIOKafkaConsumer(
        kafka_broker.TOPIC_EVENTS,
        bootstrap_servers=os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"),
        group_id="event_consumer",
        auto_offset_reset="earliest",
        enable_auto_commit=False,
    )
    try:
        await consumer.start()
        logger.info(
            "Kafka event consumer started (topic=%s)", kafka_broker.TOPIC_EVENTS
        )
    except Exception:
        logger.exception("Kafka event consumer start failed — skipping")
        return

    try:
        batch: list[str] = []
        import time

        last_flush = time.monotonic()
        async for msg in consumer:
            try:
                raw = msg.value
                payload_str = (
                    raw.decode("utf-8")
                    if isinstance(raw, (bytes, bytearray))
                    else str(raw)
                )
                batch.append(payload_str)
            except Exception:
                logger.exception("Kafka message decode failed")
                continue

            now = time.monotonic()
            if len(batch) >= 100 or (batch and now - last_flush >= 1.0):
                redis_client_local = None
                try:
                    redis_client_local = aioredis.from_url(
                        os.environ.get("REDIS_URL", "redis://redis:6379/0"),
                        decode_responses=False,
                    )
                    await _flush_event_batch(batch, redis_client_local, persist=True)
                    await consumer.commit()
                except Exception:
                    logger.exception("Kafka event batch processing failed")
                finally:
                    if redis_client_local is not None:
                        try:
                            await redis_client_local.aclose()  # type: ignore[attr-defined]
                        except Exception:
                            pass
                last_flush = now
    except asyncio.CancelledError:
        logger.info("Kafka event consumer cancelled")
        if batch:
            redis_client_local = None
            try:
                redis_client_local = aioredis.from_url(
                    os.environ.get("REDIS_URL", "redis://redis:6379/0"),
                    decode_responses=False,
                )
                await _flush_event_batch(batch, redis_client_local, persist=True)
                await consumer.commit()
            except Exception:
                logger.exception("Kafka event consumer shutdown flush failed")
            finally:
                if redis_client_local is not None:
                    try:
                        await redis_client_local.aclose()  # type: ignore[attr-defined]
                    except Exception:
                        pass
    finally:
        try:
            await consumer.stop()
        except Exception:
            logger.exception("Kafka consumer stop failed")


async def start_event_background_tasks_kafka() -> asyncio.Task | None:
    """Optional Kafka task — return None when disabled."""
    from app.services import kafka_broker

    if not kafka_broker.is_enabled():
        return None
    return asyncio.create_task(consume_events_kafka(), name="event-consumer-kafka")
