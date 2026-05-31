import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.models.event import Event
from app.models.tenant import Company
from app.models.vision import VideoRecording
from app.services.company_quota_service import get_effective_retention_days
from app.utils.event_media import clip_disk_path, remove_media_file, snapshot_disk_path
from app.utils.runtime_paths import resolve_writable_dir
from app.utils.snapshot_thumbnails import thumbnail_disk_path_for_snapshot
from worker.config import WorkerSettings

logger = logging.getLogger("worker.retention_policy")


async def run_retention_policy_loop(settings: WorkerSettings) -> None:
    """Periodically delete events/recordings/media older than tenant or global retention."""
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


async def _min_retention_days(
    session: AsyncSession,
    company_ids: list[UUID],
    *,
    kind: str,
    global_default: int,
) -> int:
    """Shortest tenant policy for orphan sweeps on shared flat media dirs."""
    days = [global_default]
    for company_id in company_ids:
        days.append(
            await get_effective_retention_days(
                session, company_id, kind=kind, global_default=global_default,
            )
        )
    return min(days)


async def _collect_referenced_media(session: AsyncSession) -> tuple[set[str], set[str]]:
    result = await session.execute(select(Event.snapshot_url, Event.clip_url))
    snapshots: set[str] = set()
    clips: set[str] = set()
    for snap_url, clip_url in result.all():
        if snap_url and snap_url.startswith("/snapshots/"):
            snapshots.add(snap_url[len("/snapshots/") :])
        if clip_url and clip_url.startswith("/clips/"):
            clips.add(clip_url[len("/clips/") :])
    return snapshots, clips


def _purge_orphan_dir(directory: str, referenced: set[str], cutoff: datetime) -> int:
    if not os.path.isdir(directory):
        return 0
    deleted = 0
    cutoff_ts = cutoff.timestamp()
    for name in os.listdir(directory):
        if name in referenced:
            continue
        path = os.path.join(directory, name)
        if not os.path.isfile(path):
            continue
        try:
            if os.path.getmtime(path) < cutoff_ts:
                os.remove(path)
                deleted += 1
        except OSError as e:
            logger.error("Failed to delete orphan media %s: %s", path, e)
    return deleted


def _delete_snapshot_files(snapshot_url: str | None) -> None:
    remove_media_file(snapshot_disk_path(snapshot_url))
    remove_media_file(thumbnail_disk_path_for_snapshot(snapshot_url))


async def _expire_event_media(
    session: AsyncSession,
    company_id: UUID,
    now: datetime,
    global_default: int,
) -> tuple[int, int]:
    """Strip snapshot/clip URLs when media age exceeds per-kind retention."""
    snapshots_days = await get_effective_retention_days(
        session, company_id, kind="snapshots", global_default=global_default,
    )
    clips_days = await get_effective_retention_days(
        session, company_id, kind="clips", global_default=global_default,
    )
    snap_cutoff = now - timedelta(days=snapshots_days)
    clip_cutoff = now - timedelta(days=clips_days)
    stripped_snaps = 0
    stripped_clips = 0

    snap_rows = await session.execute(
        select(Event).where(
            Event.company_id == company_id,
            Event.snapshot_url.isnot(None),
            Event.created_at < snap_cutoff,
        )
    )
    for evt in snap_rows.scalars().all():
        _delete_snapshot_files(evt.snapshot_url)
        evt.snapshot_url = None
        stripped_snaps += 1

    clip_rows = await session.execute(
        select(Event).where(
            Event.company_id == company_id,
            Event.clip_url.isnot(None),
            Event.created_at < clip_cutoff,
        )
    )
    for evt in clip_rows.scalars().all():
        remove_media_file(clip_disk_path(evt.clip_url))
        evt.clip_url = None
        stripped_clips += 1

    return stripped_snaps, stripped_clips


async def _run_cleanup(global_default_days: int) -> None:
    now = datetime.now(timezone.utc)
    logger.info("Running retention cleanup at %s", now.isoformat())

    async with AsyncSessionLocal() as session:
        company_ids = list((await session.execute(select(Company.id))).scalars().all())

        deleted_recordings = 0
        deleted_events = 0
        stripped_snaps = 0
        stripped_clips = 0

        for company_id in company_ids:
            events_days = await get_effective_retention_days(
                session, company_id, kind="events", global_default=global_default_days,
            )
            recordings_days = await get_effective_retention_days(
                session, company_id, kind="recordings", global_default=global_default_days,
            )

            snap_n, clip_n = await _expire_event_media(
                session, company_id, now, global_default_days,
            )
            stripped_snaps += snap_n
            stripped_clips += clip_n

            rec_cutoff = now - timedelta(days=recordings_days)
            evt_cutoff = now - timedelta(days=events_days)

            rec_stmt = select(VideoRecording).where(VideoRecording.created_at < rec_cutoff)
            rec_stmt = rec_stmt.where(VideoRecording.company_id == company_id)
            recordings = list((await session.execute(rec_stmt)).scalars().all())

            for rec in recordings:
                remove_media_file(rec.file_path if rec.file_path else None)
                await session.delete(rec)
                deleted_recordings += 1

            evt_stmt = select(Event).where(
                Event.created_at < evt_cutoff,
                Event.company_id == company_id,
            )
            events = list((await session.execute(evt_stmt)).scalars().all())

            for evt in events:
                _delete_snapshot_files(evt.snapshot_url)
                remove_media_file(clip_disk_path(evt.clip_url))
                await session.delete(evt)
                deleted_events += 1

        referenced_snaps, referenced_clips = await _collect_referenced_media(session)
        min_snap_days = await _min_retention_days(
            session, company_ids, kind="snapshots", global_default=global_default_days,
        )
        min_clip_days = await _min_retention_days(
            session, company_ids, kind="clips", global_default=global_default_days,
        )
        snap_orphan_cutoff = now - timedelta(days=min_snap_days)
        clip_orphan_cutoff = now - timedelta(days=min_clip_days)
        snapshots_dir = resolve_writable_dir("SNAPSHOTS_DIR")
        clips_dir = resolve_writable_dir("CLIPS_DIR")
        deleted_orphan_snaps = _purge_orphan_dir(
            snapshots_dir, referenced_snaps, snap_orphan_cutoff,
        )
        deleted_orphan_clips = _purge_orphan_dir(
            clips_dir, referenced_clips, clip_orphan_cutoff,
        )

        changed = any(
            (
                deleted_recordings,
                deleted_events,
                stripped_snaps,
                stripped_clips,
                deleted_orphan_snaps,
                deleted_orphan_clips,
            )
        )
        if changed:
            await session.commit()
            logger.info(
                "Retention cleanup finished. recordings=%d events=%d "
                "stripped_snaps=%d stripped_clips=%d orphan_snaps=%d orphan_clips=%d",
                deleted_recordings,
                deleted_events,
                stripped_snaps,
                stripped_clips,
                deleted_orphan_snaps,
                deleted_orphan_clips,
            )
        else:
            logger.info("Retention cleanup finished. No data needed deletion.")


# Re-export for tests (avoid importing private names via string lookup).
collect_referenced_media = _collect_referenced_media
purge_orphan_dir = _purge_orphan_dir
