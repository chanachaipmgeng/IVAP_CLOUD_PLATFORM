"""API event consumer — Redis Stream / Kafka orchestration.

Helpers live in ``event_consumer_dedup``, ``event_consumer_persist``, and
``event_consumer_notify``. This module re-exports underscored names so existing
tests and patches (``patch.object(ec, "_prepare_ingest_persist")`` etc.) keep
working.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import socket
import time
from collections.abc import Awaitable, Callable
from typing import Any

import redis.asyncio as aioredis
from prometheus_client import Counter, Gauge

from app.db.session import AsyncSessionLocal
from app.services.event_consumer_dedup import (
    EVENTS_DLQ_KEY,
    INGEST_DEDUPE_PREFIX,
    INGEST_DEDUPE_TTL_SECONDS,
    INGEST_INFLIGHT_TTL_SECONDS,
    INGEST_STATUS_DONE,
    INGEST_STATUS_PROCESSING,
    _dlq_envelope,
    _ingest_dedupe_key,
    _ingest_status_is_done,
    _ingest_status_is_processing,
    _mark_ingest_complete,
    _prepare_ingest_persist,
    _push_dlq,
    _release_ingest_slot,
)
from app.services.event_consumer_persist import (
    _E2E_LATENCY_SANITY_CAP_SECONDS,
    _event_trace_kwargs,
    _observe_e2e_latency,
    _optional_uuid,
    _try_persist_and_notify,
    _try_persist_and_notify_batch,
    event_e2e_latency,
)
from app.services.event_service import create_event
from app.services.notification_service import notify_event

logger = logging.getLogger(__name__)

# Stable import surface for tests / patches (names live in helper modules).
__all__ = [
    "EVENTS_DLQ_DEAD_KEY",
    "EVENTS_DLQ_KEY",
    "EVENTS_STREAM_GROUP",
    "EVENTS_STREAM_KEY",
    "EVENT_CHANNEL",
    "INGEST_DEDUPE_PREFIX",
    "INGEST_DEDUPE_TTL_SECONDS",
    "INGEST_INFLIGHT_TTL_SECONDS",
    "INGEST_STATUS_DONE",
    "INGEST_STATUS_PROCESSING",
    "MAX_DLQ_ATTEMPTS",
    "_E2E_LATENCY_SANITY_CAP_SECONDS",
    "AsyncSessionLocal",
    "_dlq_envelope",
    "_event_trace_kwargs",
    "_ingest_dedupe_key",
    "_ingest_status_is_done",
    "_ingest_status_is_processing",
    "_mark_ingest_complete",
    "_observe_e2e_latency",
    "_optional_uuid",
    "_prepare_ingest_persist",
    "_push_dlq",
    "_release_ingest_slot",
    "_try_persist_and_notify",
    "_try_persist_and_notify_batch",
    "consumer_restarts_total",
    "create_event",
    "event_e2e_latency",
    "events_stream_length",
    "events_stream_pending",
    "notify_event",
    "start_event_background_tasks",
    "start_event_background_tasks_kafka",
    "start_event_consumer",
]

EVENT_CHANNEL = "ai_vision:events"
EVENTS_STREAM_KEY = "ai_vision:events_stream"
EVENTS_STREAM_GROUP = "event_consumers"
EVENTS_DLQ_DEAD_KEY = "ai_vision:events_dlq_dead"
MAX_DLQ_ATTEMPTS = 10
EVENT_BATCH_MAX_SIZE = 100
EVENT_BATCH_MAX_AGE_SEC = 0.25
EVENT_CLAIM_INTERVAL_SEC = float(os.environ.get("EVENT_CLAIM_INTERVAL_SEC", "60"))
EVENT_CLAIM_MIN_IDLE_MS = int(os.environ.get("EVENT_CLAIM_MIN_IDLE_MS", "120000"))
EVENT_CLAIM_COUNT = int(os.environ.get("EVENT_CLAIM_COUNT", "100"))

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
