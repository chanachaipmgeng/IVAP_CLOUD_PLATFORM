"""Background consumer for ``ai_vision:export_queue`` (GDPR / tenant exports)."""

from __future__ import annotations

import asyncio
import logging
import os
from uuid import UUID

import redis.asyncio as aioredis

from app.services import data_export_service
from app.services.data_export_runner import run_export_job
from app.services.redis_service import EXPORT_QUEUE_KEY

logger = logging.getLogger(__name__)

EXPORT_WORKER_ENABLED = os.environ.get("ENABLE_DATA_EXPORT_WORKER", "1") not in (
    "0",
    "false",
    "",
)


async def _process_job(job_id: str) -> None:
    from app.db.session import AsyncSessionLocal
    from app.models.governance import DataExportJob

    try:
        parsed = UUID(job_id)
    except ValueError:
        logger.warning("export_worker: invalid job id %r", job_id)
        return

    async with AsyncSessionLocal() as db:
        job = await db.get(DataExportJob, parsed)
        if job is None:
            logger.warning("export_worker: job %s not found", job_id)
            return
        if job.status not in ("pending", "running"):
            logger.info("export_worker: skip job %s status=%s", job_id, job.status)
            return

        await data_export_service.mark_export_running(db, job)
        await db.commit()

        try:
            file_path = await run_export_job(db, job)
            await data_export_service.mark_export_completed(
                db, job, file_path=file_path
            )
        except Exception as exc:
            logger.exception("export_worker: job %s failed", job_id)
            await data_export_service.mark_export_completed(
                db, job, error_message=str(exc)[:2000]
            )
        await db.commit()
        logger.info("export_worker: job %s finished status=%s", job_id, job.status)


async def _loop(redis: aioredis.Redis) -> None:
    while True:
        try:
            result = await redis.blpop(EXPORT_QUEUE_KEY, timeout=5)
            if result is None:
                continue
            _, raw = result
            job_id = raw.decode() if isinstance(raw, bytes) else str(raw)
            await _process_job(job_id)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("export_worker loop error")
            await asyncio.sleep(2)


async def start_export_worker(redis: aioredis.Redis) -> asyncio.Task | None:
    if not EXPORT_WORKER_ENABLED:
        logger.info("export_worker disabled by ENABLE_DATA_EXPORT_WORKER")
        return None
    return asyncio.create_task(_loop(redis), name="export_worker")
