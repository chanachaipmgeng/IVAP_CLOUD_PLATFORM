import asyncio
import json
import logging
from uuid import UUID

import redis.asyncio as aioredis
from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models.vision import Pipeline, Camera

logger = logging.getLogger(__name__)

PIPELINE_STATUS_CHANNEL = "ai_vision:pipeline_status_updates"

async def _pipeline_health_loop(redis_client: aioredis.Redis):
    """
    Periodic task to check heartbeat of all running pipelines and publish their
    health status to a dedicated PubSub channel.
    """
    logger.info("Pipeline health monitor started")
    # Track previous state to only publish changes, or just publish periodically.
    # We will publish changes immediately, and do a full sync every 30s so clients don't go stale.
    previous_health: dict[str, bool] = {}
    loop_count = 0

    while True:
        try:
            async with AsyncSessionLocal() as db:
                stmt = select(Pipeline.id, Camera.company_id).join(Camera, Camera.id == Pipeline.camera_id).where(Pipeline.status == "running")
                result = await db.execute(stmt)
                running_pipelines = result.fetchall()

            current_ids = set()
            for pid_uuid, cid_uuid in running_pipelines:
                pid = str(pid_uuid)
                cid = str(cid_uuid)
                current_ids.add(pid)

                key = f"ai_vision:pipeline_heartbeat:{pid}"
                raw = await redis_client.get(key)
                is_healthy = raw is not None

                # Publish if changed, or every 3 loops (30s)
                if pid not in previous_health or previous_health[pid] != is_healthy or loop_count % 3 == 0:
                    status_str = "healthy" if is_healthy else "degraded"
                    payload = {
                        "pipeline_id": pid,
                        "company_id": cid,
                        "status": status_str,
                        "db_status": "running",
                        "worker_heartbeat": is_healthy,
                        "event_type": "PIPELINE_HEALTH",
                    }
                    await redis_client.publish(PIPELINE_STATUS_CHANNEL, json.dumps(payload))
                    previous_health[pid] = is_healthy

            # Remove pipelines that are no longer running from tracked state
            stale_pids = set(previous_health.keys()) - current_ids
            for spid in stale_pids:
                # Tell clients it's no longer running (maybe stopped or error)
                payload = {
                    "pipeline_id": spid,
                    "company_id": None, # or cid if we saved it
                    "status": "stopped",
                    "event_type": "PIPELINE_STOPPED"
                }
                await redis_client.publish(PIPELINE_STATUS_CHANNEL, json.dumps(payload))
                previous_health.pop(spid, None)

        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("Error in pipeline health monitor loop")

        loop_count += 1
        await asyncio.sleep(10)

async def start_pipeline_health_monitor(redis_client: aioredis.Redis) -> asyncio.Task:
    return asyncio.create_task(_pipeline_health_loop(redis_client))
