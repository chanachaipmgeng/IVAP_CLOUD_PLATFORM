import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, delete

from app.db.session import AsyncSessionLocal
from app.models.event import Event
from app.models.vision import VideoRecording
from worker.config import WorkerSettings

logger = logging.getLogger("worker.retention_policy")

async def run_retention_policy_loop(settings: WorkerSettings) -> None:
    """
    Run the retention policy loop in the background.
    Periodically checks and deletes events and video recordings older than DATA_RETENTION_DAYS.
    """
    retention_days = settings.DATA_RETENTION_DAYS
    if retention_days <= 0:
        logger.info("Data retention policy disabled (DATA_RETENTION_DAYS <= 0).")
        return

    logger.info("Starting data retention policy loop. Retention: %d days", retention_days)

    while True:
        try:
            await _run_cleanup(retention_days)
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.exception("Error during retention policy cleanup: %s", e)

        # Run every 6 hours
        await asyncio.sleep(6 * 3600)

async def _run_cleanup(retention_days: int) -> None:
    cutoff_date = datetime.now(timezone.utc) - timedelta(days=retention_days)
    logger.info("Cleaning up data older than %s", cutoff_date.isoformat())

    async with AsyncSessionLocal() as session:
        # 1. Video Recordings
        stmt = select(VideoRecording).where(VideoRecording.created_at < cutoff_date)
        result = await session.execute(stmt)
        recordings = result.scalars().all()

        deleted_recordings = 0
        for rec in recordings:
            try:
                if rec.file_path and os.path.exists(rec.file_path):
                    os.remove(rec.file_path)
            except Exception as e:
                logger.error("Failed to delete video file %s: %s", rec.file_path, e)
            
            await session.delete(rec)
            deleted_recordings += 1
        
        # 2. Events
        stmt_events = select(Event).where(Event.created_at < cutoff_date)
        result_events = await session.execute(stmt_events)
        events = result_events.scalars().all()

        deleted_events = 0
        for evt in events:
            try:
                if evt.snapshot_url and evt.snapshot_url.startswith("/app/"):
                    if os.path.exists(evt.snapshot_url):
                        os.remove(evt.snapshot_url)
                if evt.clip_url and evt.clip_url.startswith("/app/"):
                    if os.path.exists(evt.clip_url):
                        os.remove(evt.clip_url)
            except Exception as e:
                logger.error("Failed to delete event media for event %s: %s", evt.id, e)
            
            await session.delete(evt)
            deleted_events += 1

        if deleted_recordings > 0 or deleted_events > 0:
            await session.commit()
            logger.info("Retention cleanup finished. Deleted %d video recordings and %d events.", deleted_recordings, deleted_events)
        else:
            logger.info("Retention cleanup finished. No data needed deletion.")
