import asyncio
import json
import logging
from uuid import UUID

import redis.asyncio as aioredis

from app.db.session import AsyncSessionLocal
from app.models.vision import Pipeline
from app.schemas.event_schema import EventCreate
from app.services.event_service import create_event
from app.services.notification_service import notify_event

logger = logging.getLogger(__name__)

EVENT_CHANNEL = "ai_vision:events"


async def consume_events(redis_client: aioredis.Redis) -> None:
    pubsub = redis_client.pubsub()
    await pubsub.subscribe(EVENT_CHANNEL)
    logger.info("Event consumer started, listening on channel: %s", EVENT_CHANNEL)

    try:
        async for message in pubsub.listen():
            if message["type"] != "message":
                continue

            try:
                raw = message["data"]
                payload_str = raw.decode() if isinstance(raw, bytes) else raw
                event_data = json.loads(payload_str)

                pipeline_id = event_data.get("pipeline_id")
                company_id = event_data.get("company_id")
                event_type = event_data.get("event_type", "detection")
                cam_raw = event_data.get("camera_id")

                if not pipeline_id or not company_id:
                    logger.warning("Event missing pipeline_id or company_id, skipping")
                    continue

                # Lifecycle บนช่องเดียวกับ detection — ส่งต่อทาง WebSocket ได้ แต่ไม่เก็บ DB / แจ้งเตือน
                if isinstance(event_type, str) and event_type.startswith("PIPELINE_"):
                    continue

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
                            saved_event.id, event_type, pipeline_id,
                        )
                    except Exception:
                        await db.rollback()
                        logger.exception("Failed to persist event")
                        continue

                    try:
                        pl = await db.get(
                            Pipeline, UUID(str(pipeline_id)),
                        )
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

            except json.JSONDecodeError:
                logger.warning("Invalid JSON in event message")
            except Exception:
                logger.exception("Error processing event message")

    except asyncio.CancelledError:
        logger.info("Event consumer cancelled")
    finally:
        await pubsub.unsubscribe(EVENT_CHANNEL)
        await pubsub.aclose()
        logger.info("Event consumer stopped")


async def start_event_consumer(redis_client: aioredis.Redis) -> asyncio.Task:
    """ใช้ Redis client เดียวกับแอป (``app.state.redis``) — ไม่สร้าง connection ซ้ำ / ไม่ ``aclose`` ที่นี่."""
    return asyncio.create_task(consume_events(redis_client), name="event-consumer")
