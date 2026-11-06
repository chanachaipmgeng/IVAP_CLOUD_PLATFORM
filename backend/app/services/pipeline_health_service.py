import asyncio
import json
import logging
import os
from datetime import UTC, datetime, timedelta

import redis.asyncio as aioredis
from prometheus_client import Counter
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import AsyncSessionLocal
from app.models.pipeline_run_log import PipelineRunLog
from app.models.vision import Camera, Pipeline

logger = logging.getLogger(__name__)

PIPELINE_STATUS_CHANNEL = "ai_vision:pipeline_status_updates"
HEARTBEAT_KEY = "ai_vision:pipeline_heartbeat:{pid}"
RESUME_ATTEMPTS_KEY = "ivap:pipeline:resume_attempts:{pid}"

# Auto-resume: a pipeline whose DB row says "running"/"starting" but whose worker
# heartbeat (25s refresh / 90s TTL) has disappeared gets its start task
# re-enqueued — this is what brings pipelines back after a worker restart
# or crash. Bounded retries so a genuinely broken stream ends in "error"
# instead of an infinite restart loop.
AUTO_RESUME_ENABLED = os.environ.get("ENABLE_PIPELINE_AUTO_RESUME", "1") != "0"
RESUME_GRACE_SECONDS = int(os.environ.get("PIPELINE_RESUME_GRACE_SECONDS", "120"))
RESUME_MAX_ATTEMPTS = int(os.environ.get("PIPELINE_RESUME_MAX_ATTEMPTS", "3"))
RESUME_WINDOW_SECONDS = int(os.environ.get("PIPELINE_RESUME_WINDOW_SECONDS", "600"))
# Stuck ``stopping`` rows (worker died before confirming stopped) — force-clear
# after this many seconds without a heartbeat so start/stop is not deadlocked.
STOPPING_STUCK_SECONDS = int(os.environ.get("PIPELINE_STOPPING_STUCK_SECONDS", "60"))

# Registered on the API's default registry → surfaces on GET /metrics.
pipeline_auto_resume_total = Counter(
    "ai_vision_pipeline_auto_resume_total",
    "Auto-resume actions taken by the pipeline health monitor",
    ["result"],  # resumed | gave_up | force_stopped
)


async def check_and_resume_stalled_pipelines(
    db: AsyncSession, redis_client: aioredis.Redis
) -> dict[str, str]:
    """One auto-resume / stuck-state sweep. Returns {pipeline_id: action}.

    Qualifying rows:
    - ``running`` / ``starting``: no heartbeat + past grace → re-enqueue (or give up)
    - ``stopping``: no heartbeat + ``last_stopped_at`` older than
      ``STOPPING_STUCK_SECONDS`` → force ``stopped`` (worker died mid-stop)
    """
    from app.services import vision_service

    actions: dict[str, str] = {}
    now = datetime.now(UTC)
    grace_cutoff = now - timedelta(seconds=RESUME_GRACE_SECONDS)
    stopping_cutoff = now - timedelta(seconds=STOPPING_STUCK_SECONDS)

    rows = (
        (
            await db.execute(
                select(Pipeline)
                .options(
                    selectinload(Pipeline.camera).selectinload(Camera.location),
                    selectinload(Pipeline.ai_model),
                )
                .where(Pipeline.status.in_(("running", "starting", "stopping")))
            )
        )
        .scalars()
        .all()
    )

    for pipeline in rows:
        pid = str(pipeline.id)
        try:
            if await redis_client.get(HEARTBEAT_KEY.format(pid=pid)):
                continue  # alive on a worker
        except Exception:
            logger.exception("auto-resume: heartbeat check failed for %s", pid)
            continue

        # ── stuck stopping: force stopped so the user can start again ──
        if pipeline.status == "stopping":
            last_stopped = pipeline.last_stopped_at
            if last_stopped is not None and last_stopped.tzinfo is None:
                last_stopped = last_stopped.replace(tzinfo=UTC)
            if last_stopped is not None and last_stopped > stopping_cutoff:
                continue  # still within stop grace
            msg = (
                f"Force-stopped after {STOPPING_STUCK_SECONDS}s without worker "
                "heartbeat (stop never confirmed)"
            )
            await db.execute(
                update(Pipeline)
                .where(Pipeline.id == pipeline.id, Pipeline.status == "stopping")
                .values(
                    status="stopped",
                    is_active=False,
                    last_error_message=None,
                )
            )
            db.add(
                PipelineRunLog(
                    pipeline_id=pipeline.id,
                    company_id=pipeline.company_id,
                    action="stop_force",
                    status="stopped",
                    error_message=msg,
                    ai_model_version_id=pipeline.active_ai_model_version_id,
                    created_at=now,
                )
            )
            await db.commit()
            await redis_client.publish(
                PIPELINE_STATUS_CHANNEL,
                json.dumps(
                    {
                        "event_type": "PIPELINE_STOPPED",
                        "pipeline_id": pid,
                        "company_id": str(pipeline.company_id),
                        "status": "stopped",
                        "message": msg,
                    }
                ),
            )
            pipeline_auto_resume_total.labels(result="force_stopped").inc()
            actions[pid] = "force_stopped"
            logger.warning("auto-resume: force-stopped stuck pipeline %s", pid)
            continue

        # ── running / starting: grace then resume ──
        last_started = pipeline.last_started_at
        if last_started is not None and last_started.tzinfo is None:
            last_started = last_started.replace(tzinfo=UTC)
        if last_started is not None and last_started > grace_cutoff:
            continue  # recently (re)started — give the worker time to boot

        attempts_key = RESUME_ATTEMPTS_KEY.format(pid=pid)
        try:
            attempts = int(await redis_client.incr(attempts_key))
            await redis_client.expire(attempts_key, RESUME_WINDOW_SECONDS)
        except Exception:
            logger.exception("auto-resume: attempt counter failed for %s", pid)
            continue

        if attempts > RESUME_MAX_ATTEMPTS:
            msg = (
                f"Auto-resume gave up after {RESUME_MAX_ATTEMPTS} attempts in "
                f"{RESUME_WINDOW_SECONDS}s — check the camera stream / worker logs"
            )
            await db.execute(
                update(Pipeline)
                .where(Pipeline.id == pipeline.id)
                .values(
                    status="error",
                    is_active=False,
                    last_error_message=msg,
                    last_error_at=now,
                )
            )
            db.add(
                PipelineRunLog(
                    pipeline_id=pipeline.id,
                    company_id=pipeline.company_id,
                    action="auto_resume_giveup",
                    status="error",
                    error_message=msg,
                    ai_model_version_id=pipeline.active_ai_model_version_id,
                    created_at=now,
                )
            )
            await db.commit()
            await redis_client.publish(
                PIPELINE_STATUS_CHANNEL,
                json.dumps(
                    {
                        "event_type": "PIPELINE_ERROR",
                        "pipeline_id": pid,
                        "company_id": str(pipeline.company_id),
                        "status": "error",
                        "message": msg,
                    }
                ),
            )
            pipeline_auto_resume_total.labels(result="gave_up").inc()
            actions[pid] = "gave_up"
            logger.warning("auto-resume: gave up on pipeline %s (%s)", pid, msg)
            continue

        # Re-check status — a concurrent user stop must win over auto-resume.
        fresh = await db.scalar(
            select(Pipeline.status).where(Pipeline.id == pipeline.id)
        )
        if fresh not in ("running", "starting"):
            logger.info(
                "auto-resume: skip pipeline %s — status is now %r (user stop?)",
                pid,
                fresh,
            )
            actions[pid] = "skipped_status_changed"
            continue

        payload = await vision_service.build_pipeline_start_payload(db, pipeline)
        from app.services.redis_service import TASK_QUEUE_KEY

        await redis_client.rpush(TASK_QUEUE_KEY, json.dumps(payload))
        await db.execute(
            update(Pipeline)
            .where(
                Pipeline.id == pipeline.id,
                Pipeline.status.in_(("running", "starting")),
            )
            .values(last_started_at=now, status="starting", is_active=True)
        )
        db.add(
            PipelineRunLog(
                pipeline_id=pipeline.id,
                company_id=pipeline.company_id,
                action="auto_resume",
                status="starting",
                ai_model_version_id=pipeline.active_ai_model_version_id,
                created_at=now,
            )
        )
        await db.commit()
        pipeline_auto_resume_total.labels(result="resumed").inc()
        actions[pid] = "resumed"
        logger.info(
            "auto-resume: re-enqueued pipeline %s (attempt %d/%d)",
            pid,
            attempts,
            RESUME_MAX_ATTEMPTS,
        )

    return actions


async def _pipeline_health_loop(redis_client: aioredis.Redis):
    """
    Periodic task to check heartbeat of all running pipelines, publish their
    health status to a dedicated PubSub channel, and auto-resume pipelines
    whose worker died (see check_and_resume_stalled_pipelines).
    """
    logger.info(
        "Pipeline health monitor started (auto_resume=%s grace=%ds max_attempts=%d "
        "stopping_stuck=%ds)",
        AUTO_RESUME_ENABLED,
        RESUME_GRACE_SECONDS,
        RESUME_MAX_ATTEMPTS,
        STOPPING_STUCK_SECONDS,
    )
    # Track previous state to only publish changes, or just publish periodically.
    # We will publish changes immediately, and do a full sync every 30s so clients don't go stale.
    previous_health: dict[str, bool] = {}
    loop_count = 0

    while True:
        try:
            async with AsyncSessionLocal() as db:
                stmt = (
                    select(Pipeline.id, Camera.company_id, Pipeline.status)
                    .join(Camera, Camera.id == Pipeline.camera_id)
                    .where(Pipeline.status.in_(("running", "starting")))
                )
                result = await db.execute(stmt)
                running_pipelines = result.fetchall()

            current_ids = set()
            for pid_uuid, cid_uuid, db_status in running_pipelines:
                pid = str(pid_uuid)
                cid = str(cid_uuid)
                current_ids.add(pid)

                key = HEARTBEAT_KEY.format(pid=pid)
                raw = await redis_client.get(key)
                is_healthy = raw is not None

                # Publish if changed, or every 3 loops (30s)
                if (
                    pid not in previous_health
                    or previous_health[pid] != is_healthy
                    or loop_count % 3 == 0
                ):
                    status_str = "healthy" if is_healthy else "degraded"
                    payload = {
                        "pipeline_id": pid,
                        "company_id": cid,
                        "status": status_str,
                        "db_status": db_status,
                        "worker_heartbeat": is_healthy,
                        "event_type": "PIPELINE_HEALTH",
                    }
                    await redis_client.publish(
                        PIPELINE_STATUS_CHANNEL, json.dumps(payload)
                    )
                    previous_health[pid] = is_healthy

            # Remove pipelines that are no longer running from tracked state
            stale_pids = set(previous_health.keys()) - current_ids
            for spid in stale_pids:
                # Tell clients it's no longer running (maybe stopped or error)
                payload = {
                    "pipeline_id": spid,
                    "company_id": None,  # or cid if we saved it
                    "status": "stopped",
                    "event_type": "PIPELINE_STOPPED",
                }
                await redis_client.publish(PIPELINE_STATUS_CHANNEL, json.dumps(payload))
                previous_health.pop(spid, None)

            if AUTO_RESUME_ENABLED:
                async with AsyncSessionLocal() as db:
                    await check_and_resume_stalled_pipelines(db, redis_client)

        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("Error in pipeline health monitor loop")

        loop_count += 1
        await asyncio.sleep(10)


async def start_pipeline_health_monitor(redis_client: aioredis.Redis) -> asyncio.Task:
    return asyncio.create_task(_pipeline_health_loop(redis_client))
