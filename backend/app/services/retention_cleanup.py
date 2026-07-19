"""Daily per-tenant data-retention cleanup (leader-gated singleton).

Consumes the per-tenant policy from ``company_settings.retention_policy``
(PUT /settings/retention) via ``get_effective_retention_days``, falling back
to env defaults. Each pass, per company:

* **media-only purge** — snapshots/clips of events older than their media
  retention are unlinked from disk and the event's URL set to NULL (images are
  the PDPA-sensitive part; the metadata row may live longer)
* **events purge** — events older than the events retention are deleted in
  batches, unlinking any remaining media first
* an ``audit_logs`` row (``retention.cleanup``) records what was purged

Env knobs:
  ENABLE_RETENTION_CLEANUP            1 (default) / 0
  RETENTION_CLEANUP_INTERVAL_SECONDS  default 86400 (daily)
  RETENTION_EVENTS_DAYS_DEFAULT       default 365; <=0 disables event deletion
  RETENTION_SNAPSHOTS_DAYS_DEFAULT    default 90;  <=0 disables the media pass
  RETENTION_CLIPS_DAYS_DEFAULT        default 90;  <=0 disables the media pass
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.models.event import Event
from app.models.tenant import Company
from app.services import audit_service
from app.services.company_quota_service import get_effective_retention_days
from app.utils.runtime_paths import media_directories

logger = logging.getLogger(__name__)

CHECK_INTERVAL_SECONDS = int(os.environ.get("RETENTION_CLEANUP_INTERVAL_SECONDS", str(24 * 60 * 60)))
EVENTS_DAYS_DEFAULT = int(os.environ.get("RETENTION_EVENTS_DAYS_DEFAULT", "365"))
SNAPSHOTS_DAYS_DEFAULT = int(os.environ.get("RETENTION_SNAPSHOTS_DAYS_DEFAULT", "90"))
CLIPS_DAYS_DEFAULT = int(os.environ.get("RETENTION_CLIPS_DAYS_DEFAULT", "90"))

_BATCH_SIZE = 500

_URL_DIRS = {
    "/snapshots/": "snapshots",
    "/clips/": "clips",
}


def _unlink_media_url(url: str | None) -> bool:
    """Best-effort delete of a media file referenced by ``/snapshots/..`` or
    ``/clips/..``. Path-traversal safe: the resolved path must stay inside the
    media root. Returns True when a file was actually removed."""
    if not url:
        return False
    for prefix, dir_key in _URL_DIRS.items():
        if not url.startswith(prefix):
            continue
        base = os.path.normpath(media_directories()[dir_key])
        rel = url[len(prefix):].lstrip("/")
        path = os.path.normpath(os.path.join(base, rel))
        if path != base and not path.startswith(base + os.sep):
            return False
        try:
            if os.path.isfile(path):
                os.remove(path)
                return True
        except OSError:
            logger.warning("retention: could not delete media file %s", path)
        return False
    return False


async def _purge_media_only(
    db: AsyncSession, company_id, column, cutoff: datetime
) -> int:
    """Unlink media files for events older than ``cutoff`` and NULL the URL."""
    removed = 0
    while True:
        rows = (
            await db.execute(
                select(Event.id, column)
                .where(
                    Event.company_id == company_id,
                    Event.created_at < cutoff,
                    column.is_not(None),
                )
                .limit(_BATCH_SIZE)
            )
        ).all()
        if not rows:
            return removed
        for _, url in rows:
            if _unlink_media_url(url):
                removed += 1
        ids = [r[0] for r in rows]
        await db.execute(
            update(Event).where(Event.id.in_(ids)).values({column: None})
        )
        await db.commit()


async def _purge_events(db: AsyncSession, company_id, cutoff: datetime) -> tuple[int, int]:
    """Delete events older than ``cutoff`` in batches, media files first."""
    deleted = files = 0
    while True:
        rows = (
            await db.execute(
                select(Event.id, Event.snapshot_url, Event.clip_url)
                .where(Event.company_id == company_id, Event.created_at < cutoff)
                .limit(_BATCH_SIZE)
            )
        ).all()
        if not rows:
            return deleted, files
        for _, snap, clip in rows:
            files += int(_unlink_media_url(snap))
            files += int(_unlink_media_url(clip))
        ids = [r[0] for r in rows]
        result = await db.execute(delete(Event).where(Event.id.in_(ids)))
        deleted += result.rowcount or 0
        await db.commit()


async def run_retention_pass(db: AsyncSession) -> dict[str, dict]:
    """One full pass over all active companies. Returns per-company stats
    (companies with nothing to purge are omitted)."""
    now = datetime.now(timezone.utc)
    summary: dict[str, dict] = {}

    companies = (await db.execute(select(Company))).scalars().all()
    for company in companies:
        events_days = await get_effective_retention_days(
            db, company.id, kind="events", global_default=EVENTS_DAYS_DEFAULT
        )
        snapshots_days = await get_effective_retention_days(
            db, company.id, kind="snapshots", global_default=SNAPSHOTS_DAYS_DEFAULT
        )
        clips_days = await get_effective_retention_days(
            db, company.id, kind="clips", global_default=CLIPS_DAYS_DEFAULT
        )

        stats = {"events_deleted": 0, "media_files_deleted": 0}
        if snapshots_days > 0:
            stats["media_files_deleted"] += await _purge_media_only(
                db, company.id, Event.snapshot_url, now - timedelta(days=snapshots_days)
            )
        if clips_days > 0:
            stats["media_files_deleted"] += await _purge_media_only(
                db, company.id, Event.clip_url, now - timedelta(days=clips_days)
            )
        if events_days > 0:
            deleted, files = await _purge_events(
                db, company.id, now - timedelta(days=events_days)
            )
            stats["events_deleted"] += deleted
            stats["media_files_deleted"] += files

        if stats["events_deleted"] or stats["media_files_deleted"]:
            await audit_service.record(
                db,
                action="retention.cleanup",
                resource_type="retention",
                company_id=company.id,
                resource_id=str(company.id),
                detail={
                    **stats,
                    "events_days": events_days,
                    "snapshots_days": snapshots_days,
                    "clips_days": clips_days,
                },
            )
            await db.commit()
            summary[str(company.id)] = stats
            logger.info(
                "retention: company=%s purged events=%d media_files=%d",
                company.id, stats["events_deleted"], stats["media_files_deleted"],
            )
    return summary


async def _cleanup_loop() -> None:
    logger.info("retention cleanup started (interval=%ds)", CHECK_INTERVAL_SECONDS)
    while True:
        try:
            async with AsyncSessionLocal() as db:
                await run_retention_pass(db)
        except asyncio.CancelledError:
            logger.info("retention cleanup cancelled")
            raise
        except Exception:
            logger.exception("retention cleanup error")
        try:
            await asyncio.sleep(CHECK_INTERVAL_SECONDS)
        except asyncio.CancelledError:
            logger.info("retention cleanup cancelled (during sleep)")
            raise


async def start_retention_cleanup() -> asyncio.Task:
    if os.environ.get("ENABLE_RETENTION_CLEANUP", "1") == "0":
        async def _noop() -> None:
            while True:
                await asyncio.sleep(3600)
        return asyncio.create_task(_noop(), name="retention-cleanup-disabled")
    return asyncio.create_task(_cleanup_loop(), name="retention-cleanup")
