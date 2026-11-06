"""Background task: silent-failure detector (Phase 1.4).

ตรวจสภาพ pipeline ที่ ``is_active=True`` + camera ``is_active=True`` แต่
ไม่มี ``Event`` ใหม่ใน N ชั่วโมง (default 12) → publish ``MODEL_HEALTH_DEGRADED``
ไปยัง Redis ``ai_vision:pipeline_status_updates`` channel เพื่อให้ Frontend แสดง alert
และ notification service ส่งแจ้งเตือนตาม channel ปกติ.

หากต้องการตัด silent ผ่านการเช็ค worker heartbeat: เราเช็ค
``ai_vision:pipeline_heartbeat:{id}`` ใน Redis ก่อน — ถ้า heartbeat หมดอายุ
แสดงว่า worker หลุด (จัดการโดย ``pipeline_health_service`` อยู่แล้ว) → ข้าม
silent_failure detection.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from datetime import UTC, datetime, timedelta

import redis.asyncio as aioredis
from sqlalchemy import func, select

logger = logging.getLogger(__name__)


SILENT_FAILURE_ENABLED = os.environ.get("ENABLE_SILENT_FAILURE_DETECTOR", "1") not in (
    "0",
    "false",
    "",
)
SILENT_FAILURE_INTERVAL_SECONDS = int(
    os.environ.get("SILENT_FAILURE_INTERVAL_SECONDS", "1800")
)
SILENT_FAILURE_THRESHOLD_HOURS = int(
    os.environ.get("SILENT_FAILURE_THRESHOLD_HOURS", "12")
)

# Must match RedisService.PIPELINE_STATUS_CHANNEL / /ws/pipeline-status subscribers.
PIPELINE_STATUS_CHANNEL = "ai_vision:pipeline_status_updates"
PIPELINE_HEARTBEAT_PREFIX = "ai_vision:pipeline_heartbeat:"


async def _detect_once(redis_client: aioredis.Redis) -> None:
    from app.db.session import AsyncSessionLocal
    from app.models.drift_alert import ALERT_SILENT_FAILURE, ModelDriftAlert
    from app.models.event import Event
    from app.models.vision import Camera, Pipeline

    cutoff = datetime.now(UTC) - timedelta(hours=SILENT_FAILURE_THRESHOLD_HOURS)

    async with AsyncSessionLocal() as db:
        # Get all active pipelines with their cameras
        rows = (
            await db.execute(
                select(Pipeline, Camera)
                .join(Camera, Pipeline.camera_id == Camera.id)
                .where(
                    Pipeline.is_active.is_(True),
                    Camera.is_active.is_(True),
                    Pipeline.status == "running",
                )
            )
        ).all()

        for pipe, camera in rows:
            # Skip if worker is not alive (handled by pipeline_health_service)
            try:
                hb = await redis_client.get(PIPELINE_HEARTBEAT_PREFIX + str(pipe.id))
            except Exception:
                hb = None
            if hb is None:
                continue  # worker dead — handled elsewhere

            last_event_at = await db.scalar(
                select(func.max(Event.created_at)).where(Event.pipeline_id == pipe.id)
            )

            # If pipeline never produced an event yet, give it a grace period
            if last_event_at is None and pipe.created_at and pipe.created_at >= cutoff:
                continue
            if last_event_at is not None and last_event_at >= cutoff:
                continue

            # Open new alert only if no existing "open" silent_failure alert for this pipeline
            exists = await db.scalar(
                select(ModelDriftAlert.id)
                .where(
                    ModelDriftAlert.pipeline_id == pipe.id,
                    ModelDriftAlert.alert_type == ALERT_SILENT_FAILURE,
                    ModelDriftAlert.status == "open",
                )
                .limit(1)
            )
            if exists is not None:
                continue

            alert = ModelDriftAlert(
                company_id=camera.company_id,
                pipeline_id=pipe.id,
                camera_id=camera.id,
                ai_model_id=pipe.model_id,
                alert_type=ALERT_SILENT_FAILURE,
                metric="last_event_age_hours",
                current_value=SILENT_FAILURE_THRESHOLD_HOURS,
                severity="warning",
                detail={
                    "last_event_at": last_event_at.isoformat()
                    if last_event_at
                    else None,
                    "threshold_hours": SILENT_FAILURE_THRESHOLD_HOURS,
                },
            )
            db.add(alert)

            # Publish to pipeline status channel for the frontend WS
            try:
                ev = {
                    "pipeline_id": str(pipe.id),
                    "company_id": str(camera.company_id),
                    "event_type": "MODEL_HEALTH_DEGRADED",
                    "status": "running",
                    "payload": {
                        "reason": "silent_failure",
                        "threshold_hours": SILENT_FAILURE_THRESHOLD_HOURS,
                        "last_event_at": last_event_at.isoformat()
                        if last_event_at
                        else None,
                    },
                    "timestamp": datetime.now(UTC).isoformat(),
                }
                await redis_client.publish(PIPELINE_STATUS_CHANNEL, json.dumps(ev))
            except Exception:
                logger.exception("publish MODEL_HEALTH_DEGRADED failed for %s", pipe.id)

        await db.commit()


async def _loop(redis_client: aioredis.Redis) -> None:
    while True:
        try:
            await _detect_once(redis_client)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("silent_failure_detector loop error")
        await asyncio.sleep(SILENT_FAILURE_INTERVAL_SECONDS)


async def start_silent_failure_detector(
    redis_client: aioredis.Redis,
) -> asyncio.Task | None:
    if not SILENT_FAILURE_ENABLED:
        logger.info("silent_failure_detector disabled")
        return None
    return asyncio.create_task(_loop(redis_client), name="silent_failure_detector")
