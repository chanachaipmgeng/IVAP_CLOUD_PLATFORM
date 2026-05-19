import asyncio
import json
import logging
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


def _dlq_envelope(raw_payload: str, fail_count: int) -> str:
    return json.dumps({"raw": raw_payload, "n": fail_count}, separators=(",", ":"))


async def _push_dlq(redis_client: aioredis.Redis, raw_payload: str, fail_count: int = 0) -> None:
    try:
        await redis_client.lpush(EVENTS_DLQ_KEY, _dlq_envelope(raw_payload, fail_count))
    except Exception:
        logger.exception("Failed to push event to DLQ")


async def _try_persist_and_notify(payload_str: str) -> Literal["skip", "ok", "fail"]:
    """Parse Redis payload, persist + notify. ``fail`` = DB persist ล้มเหลว (ควร DLQ)."""
    try:
        event_data: dict[str, Any] = json.loads(payload_str)
    except json.JSONDecodeError:
        logger.warning("Invalid JSON in event payload (DLQ or channel)")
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

                outcome = await _try_persist_and_notify(payload_str)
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
