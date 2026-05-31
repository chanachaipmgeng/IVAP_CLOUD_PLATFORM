import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models.event import Event
from app.models.tenant import Company
from app.models.vision import VideoRecording
from app.services.company_quota_service import get_effective_retention_days
from worker.config import WorkerSettings

logger = logging.getLogger("worker.retention_policy")


async def run_retention_policy_loop(settings: WorkerSettings) -> None:
    """Periodically delete events/recordings older than tenant or global retention."""
    global_days = settings.DATA_RETENTION_DAYS
    if global_days <= 0:
        logger.info("Data retention policy disabled (DATA_RETENTION_DAYS <= 0).")
        return

    logger.info(
        "Starting data retention policy loop. Global default: %d days",
        global_days,
    )

    while True:
        try:
            await _run_cleanup(global_days)
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.exception("Error during retention policy cleanup: %s", e)

        await asyncio.sleep(6 * 3600)


async def _run_cleanup(global_default_days: int) -> None:
    now = datetime.now(timezone.utc)
    logger.info("Running retention cleanup at %s", now.isoformat())

    async with AsyncSessionLocal() as session:
        companies = list((await session.execute(select(Company.id))).scalars().all())
        if not companies:
            companies = [None]

        deleted_recordings = 0
        deleted_events = 0

        for company_id in companies:
            if company_id is None:
                events_days = recordings_days = global_default_days
            else:
                events_days = await get_effective_retention_days(
                    session, company_id, kind="events", global_default=global_default_days,
                )
                recordings_days = await get_effective_retention_days(
                    session, company_id, kind="recordings", global_default=global_default_days,
                )

            rec_cutoff = now - timedelta(days=recordings_days)
            evt_cutoff = now - timedelta(days=events_days)

            rec_stmt = select(VideoRecording).where(VideoRecording.created_at < rec_cutoff)
            if company_id is not None:
                rec_stmt = rec_stmt.where(VideoRecording.company_id == company_id)
            recordings = list((await session.execute(rec_stmt)).scalars().all())

            for rec in recordings:
                try:
                    if rec.file_path and os.path.exists(rec.file_path):
                        os.remove(rec.file_path)
                except Exception as e:
                    logger.error("Failed to delete video file %s: %s", rec.file_path, e)
                await session.delete(rec)
                deleted_recordings += 1

            evt_stmt = select(Event).where(Event.created_at < evt_cutoff)
            if company_id is not None:
                evt_stmt = evt_stmt.where(Event.company_id == company_id)
            events = list((await session.execute(evt_stmt)).scalars().all())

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
            logger.info(
                "Retention cleanup finished. Deleted %d recordings and %d events.",
                deleted_recordings,
                deleted_events,
            )
        else:
            logger.info("Retention cleanup finished. No data needed deletion.")
