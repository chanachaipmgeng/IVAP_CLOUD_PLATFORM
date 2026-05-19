import asyncio
import hashlib
import json
import logging
import os
from typing import Any, Literal
from uuid import UUID

import redis.asyncio as aioredis

from app.db.session import AsyncSessionLocal
from app.models.vision import Pipeline
from app.schemas.event_schema import EventCreate
from app.services.event_service import create_event
from app.services.notification_service import notify_event

logger = logging.getLogger(__name__)

EVENT_CHANNEL = "ai_vision:events"
EVENTS_DLQ_KEY = "ai_vision:events_dlq"
EVENTS_DLQ_DEAD_KEY = "ai_vision:events_dlq_dead"
MAX_DLQ_ATTEMPTS = 10
EVENT_DEDUP_PREFIX = "ai_vision:event_dedup:"
EVENT_DEDUP_TTL_SECONDS = int(os.environ.get("EVENT_DEDUP_TTL_SECONDS", str(24 * 3600)))


def _event_dedup_key(event_data: dict[str, Any]) -> str | None:
    """Stable idempotency key for worker payloads (Redis + Kafka share the same JSON)."""
    pipeline_id = event_data.get("pipeline_id")
    timestamp = event_data.get("timestamp")
    if not pipeline_id or not timestamp:
        return None
    event_type = event_data.get("event_type", "detection")
    payload = event_data.get("payload")
    frame_number = ""
    if isinstance(payload, dict):
        frame_number = payload.get("frame_number", "")
    snapshot_url = event_data.get("snapshot_url") or ""
    raw = f"{pipeline_id}|{timestamp}|{event_type}|{frame_number}|{snapshot_url}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]
    return f"{EVENT_DEDUP_PREFIX}{digest}"


async def _claim_event_processing(
    redis_client: aioredis.Redis | None,
    event_data: dict[str, Any],
) -> bool:
    """Return True when this consumer should persist/notify (first claimant wins)."""
    if redis_client is None:
        return True
    key = _event_dedup_key(event_data)
    if key is None:
        return True
    try:
        claimed = await redis_client.set(
            key,
            b"1",
            nx=True,
            ex=EVENT_DEDUP_TTL_SECONDS,
        )
        return bool(claimed)
    except Exception:
        logger.exception("Event dedup claim failed (key=%s) — proceeding", key)
        return True


async def _release_event_dedup(
    redis_client: aioredis.Redis | None,
    event_data: dict[str, Any],
) -> None:
    """Allow DLQ retry after a failed persist (claim is taken before insert)."""
    if redis_client is None:
        return
    key = _event_dedup_key(event_data)
    if key is None:
        return
    try:
        await redis_client.delete(key)
    except Exception:
        logger.exception("Event dedup release failed (key=%s)", key)


def _dlq_envelope(raw_payload: str, fail_count: int) -> str:
    return json.dumps({"raw": raw_payload, "n": fail_count}, separators=(",", ":"))


async def _push_dlq(redis_client: aioredis.Redis, raw_payload: str, fail_count: int = 0) -> None:
    try:
        await redis_client.lpush(EVENTS_DLQ_KEY, _dlq_envelope(raw_payload, fail_count))
    except Exception:
        logger.exception("Failed to push event to DLQ")


async def _try_persist_and_notify(
    payload_str: str,
    redis_client: aioredis.Redis | None = None,
) -> Literal["skip", "ok", "fail"]:
    """Parse Redis payload, persist + notify. ``fail`` = DB persist ล้มเหลว (ควร DLQ)."""
    try:
        event_data: dict[str, Any] = json.loads(payload_str)
    except json.JSONDecodeError:
        logger.warning("Invalid JSON in event payload (DLQ or channel)")
        return "skip"

    if not await _claim_event_processing(redis_client, event_data):
        return "skip"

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

    async with AsyncSessionLocal() as db:
        try:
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
            await _release_event_dedup(redis_client, event_data)
            return "fail"

        try:
            pl = await db.get(Pipeline, UUID(str(pipeline_id)))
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
            )
        except Exception:
            logger.exception("Failed to send notification for event")

    return "ok"


async def _try_persist_and_notify_batch(payload_strs: list[str], redis_client: aioredis.Redis) -> None:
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

            if not await _claim_event_processing(redis_client, event_data):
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

    from app.services.event_service import create_events_bulk
    from sqlalchemy import select

    async with AsyncSessionLocal() as db:
        try:
            creates = [e[2] for e in valid_events]
            saved_events = await create_events_bulk(db, creates)
            await db.commit()
            logger.info("Bulk persisted %d events", len(saved_events))
            
            pipe_ids = list({e[2].pipeline_id for e in valid_events})
            stmt = select(Pipeline.id, Pipeline.ai_config).where(Pipeline.id.in_(pipe_ids))
            res = await db.execute(stmt)
            pipe_configs = {r.id: r.ai_config for r in res.all()}
            
            for raw, event_data, event_create in valid_events:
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
                    )
                except Exception:
                    logger.exception("Failed to send notification for event in bulk")
        except Exception:
            await db.rollback()
            logger.exception("Failed to persist bulk events")
            for _raw, event_data, _ in valid_events:
                await _release_event_dedup(redis_client, event_data)
            for raw, _, _ in valid_events:
                await _push_dlq(redis_client, raw, 0)
            for f in failed_payloads:
                await _push_dlq(redis_client, f, 0)
            return

    for f in failed_payloads:
        await _push_dlq(redis_client, f, 0)


async def consume_events(redis_client: aioredis.Redis) -> None:
    pubsub = redis_client.pubsub()
    await pubsub.subscribe(EVENT_CHANNEL)
    logger.info("Event consumer started, listening on channel: %s", EVENT_CHANNEL)

    batch = []
    import time
    last_flush = time.monotonic()

    try:
        while True:
            try:
                message = await asyncio.wait_for(pubsub.get_message(ignore_subscribe_messages=True), timeout=1.0)
                if message and message["type"] == "message":
                    raw = message["data"]
                    payload_str = raw.decode() if isinstance(raw, bytes) else raw
                    batch.append(payload_str)
            except asyncio.TimeoutError:
                pass
            except Exception:
                logger.exception("Error receiving from pubsub")

            now = time.monotonic()
            if len(batch) >= 100 or (len(batch) > 0 and now - last_flush >= 1.0):
                await _try_persist_and_notify_batch(batch, redis_client)
                batch.clear()
                last_flush = now

    except asyncio.CancelledError:
        if batch:
            await _try_persist_and_notify_batch(batch, redis_client)
            batch.clear()
        logger.info("Event consumer cancelled")
    finally:
        await pubsub.unsubscribe(EVENT_CHANNEL)
        await pubsub.aclose()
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

                outcome = await _try_persist_and_notify(payload_str, redis_client)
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


async def start_event_background_tasks(
    redis_client: aioredis.Redis,
) -> tuple[asyncio.Task, asyncio.Task]:
    """Pub/sub consumer + DLQ retry loop — ใช้ Redis client เดียวกับแอป."""
    t1 = asyncio.create_task(consume_events(redis_client), name="event-consumer")
    t2 = asyncio.create_task(consume_events_dlq(redis_client), name="event-dlq")
    return t1, t2


async def start_event_consumer(redis_client: aioredis.Redis) -> asyncio.Task:
    """Backward-compatible: เฉพาะ pub/sub consumer (ชื่อเดิมในเทสบางตัว)."""
    return asyncio.create_task(consume_events(redis_client), name="event-consumer")


# ── Phase 5 plan: Kafka consumer (feature-flagged) ──
#
# เมื่อ ENABLE_KAFKA_BROKER=1 และ aiokafka พร้อม — ระบบจะสมัครรับ event เพิ่ม
# จาก topic ``ai_vision.events`` (กลุ่ม ``event_consumer_kafka``) คู่กับ Redis Pub/Sub.
# Worker publish ทั้งสองช่องทาง — API dedupe ด้วย Redis SET NX ก่อน persist
# (``_claim_event_processing``) เพื่อไม่ให้เกิดแถวซ้ำและแจ้งเตือนซ้ำ.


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
        group_id=os.environ.get("KAFKA_EVENT_CONSUMER_GROUP_ID", "event_consumer_kafka"),
        auto_offset_reset="earliest",
        enable_auto_commit=False,
    )
    try:
        await consumer.start()
        logger.info("Kafka event consumer started (topic=%s)", kafka_broker.TOPIC_EVENTS)
    except Exception:
        logger.exception("Kafka event consumer start failed — skipping")
        return

    redis_client_local: aioredis.Redis | None = None
    try:
        redis_client_local = aioredis.from_url(
            os.environ.get("REDIS_URL", "redis://redis:6379/0"),
            decode_responses=False,
        )
    except Exception:
        logger.exception("Kafka consumer could not connect to Redis for dedup/DLQ")

    try:
        batch: list[str] = []
        import time
        last_flush = time.monotonic()
        async for msg in consumer:
            try:
                raw = msg.value
                payload_str = raw.decode("utf-8") if isinstance(raw, (bytes, bytearray)) else str(raw)
                batch.append(payload_str)
            except Exception:
                logger.exception("Kafka message decode failed")
                continue

            now = time.monotonic()
            if len(batch) >= 100 or (batch and now - last_flush >= 1.0):
                try:
                    await _try_persist_and_notify_batch(batch, redis_client_local)
                    await consumer.commit()
                except Exception:
                    logger.exception("Kafka event batch processing failed")
                batch.clear()
                last_flush = now
    except asyncio.CancelledError:
        if batch:
            try:
                await _try_persist_and_notify_batch(batch, redis_client_local)
                await consumer.commit()
            except Exception:
                logger.exception("Kafka event batch flush on cancel failed")
        logger.info("Kafka event consumer cancelled")
    finally:
        if redis_client_local is not None:
            try:
                await redis_client_local.aclose()  # type: ignore[attr-defined]
            except Exception:
                pass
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
