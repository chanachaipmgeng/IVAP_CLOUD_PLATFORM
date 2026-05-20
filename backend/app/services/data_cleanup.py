import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, delete
from app.db.session import AsyncSessionLocal
from app.models.event import Event

logger = logging.getLogger(__name__)

# Default retention days: 30
RETENTION_DAYS = int(os.environ.get("DATA_RETENTION_DAYS", "30"))
CLEANUP_INTERVAL_SECONDS = 24 * 60 * 60  # 24 hours
SNAPSHOTS_DIR = os.environ.get("SNAPSHOTS_DIR", "/app/snapshots")
CLIPS_DIR = os.environ.get("CLIPS_DIR", "/app/clips")

async def cleanup_old_data() -> None:
    logger.info("Data cleanup task started, retention: %d days", RETENTION_DAYS)

    while True:
        try:
            cutoff_date = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)

            async with AsyncSessionLocal() as db:
                # Find old events to delete their associated files
                stmt = select(Event).where(Event.created_at < cutoff_date)
                result = await db.execute(stmt)
                old_events = result.scalars().all()

                deleted_files = 0
                for event in old_events:
                    # Delete snapshot file if exists
                    if event.snapshot_url and event.snapshot_url.startswith("/snapshots/"):
                        rel_path = event.snapshot_url.replace("/snapshots/", "", 1)
                        file_path = os.path.join(SNAPSHOTS_DIR, rel_path)
                        if os.path.exists(file_path):
                            try:
                                os.remove(file_path)
                                deleted_files += 1
                            except OSError:
                                logger.warning("Failed to delete file: %s", file_path)

                    # Delete clip file if exists
                    if event.clip_url and event.clip_url.startswith("/clips/"):
                        rel_path = event.clip_url.replace("/clips/", "", 1)
                        file_path = os.path.join(CLIPS_DIR, rel_path)
                        if os.path.exists(file_path):
                            try:
                                os.remove(file_path)
                                deleted_files += 1
                            except OSError:
                                logger.warning("Failed to delete file: %s", file_path)

                # Delete records from database
                delete_stmt = delete(Event).where(Event.created_at < cutoff_date)
                result = await db.execute(delete_stmt)
                deleted_rows = result.rowcount

                await db.commit()

                if deleted_rows > 0 or deleted_files > 0:
                    logger.info("Cleanup complete: deleted %d events and %d files older than %s",
                               deleted_rows, deleted_files, cutoff_date.isoformat())

        except asyncio.CancelledError:
            logger.info("Data cleanup task cancelled")
            break
        except Exception:
            logger.exception("Error during data cleanup")

        # Sleep until next interval
        await asyncio.sleep(CLEANUP_INTERVAL_SECONDS)

async def start_data_cleanup_task() -> asyncio.Task:
    task = asyncio.create_task(cleanup_old_data(), name="data-cleanup")
    return task
