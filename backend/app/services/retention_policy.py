import asyncio
import logging
import os
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.models.event import Event
from app.models.governance import DataExportJob
from app.models.tenant import Company, Location
from app.models.vision import Camera, VideoRecording
from app.services import audit_service
from app.services.company_quota_service import get_effective_retention_days
from app.utils.event_media import clip_disk_path, remove_media_file, snapshot_disk_path
from app.utils.runtime_paths import resolve_writable_dir
from app.utils.snapshot_thumbnails import thumbnail_disk_path_for_snapshot

logger = logging.getLogger(__name__)

# Consolidated 2026-07-20: this is the single retention enforcer for the 8
# categories the settings UI exposes (events, recordings, snapshots, clips,
# playground, exports, camera_streams, floor_plans) plus an orphan-only sweep
# for camera_previews (reuses snapshots_days; never deletes DB-referenced files).
# Started by the API's leader-gated maintenance supervisor (app/main.py) —
# exactly-once across API replicas — NOT by the AI worker anymore.

CHECK_INTERVAL_SECONDS = int(
    os.environ.get("DATA_RETENTION_INTERVAL_SECONDS", str(6 * 3600))
)


def _global_retention_days() -> int:
    return int(os.environ.get("DATA_RETENTION_DAYS", "30"))


async def _retention_loop(global_days: int) -> None:
    logger.info(
        "Data retention loop started (global default %d days, interval %ds)",
        global_days,
        CHECK_INTERVAL_SECONDS,
    )
    while True:
        try:
            await _run_cleanup(global_days)
        except asyncio.CancelledError:
            logger.info("Data retention loop cancelled")
            raise
        except Exception:
            logger.exception("Error during retention policy cleanup")
        try:
            await asyncio.sleep(CHECK_INTERVAL_SECONDS)
        except asyncio.CancelledError:
            logger.info("Data retention loop cancelled (during sleep)")
            raise


async def start_data_retention() -> asyncio.Task:
    """Leader-gated entry point for the API maintenance supervisor.

    Disabled when ``DATA_RETENTION_DAYS <= 0`` (keeps everything forever); the
    task still exists so the supervisor's task set is stable."""
    global_days = _global_retention_days()
    if global_days <= 0:
        logger.info("Data retention disabled (DATA_RETENTION_DAYS <= 0)")

        async def _noop() -> None:
            # Park forever (cancellable) so the supervisor's task set stays stable.
            await asyncio.Event().wait()

        return asyncio.create_task(_noop(), name="data-retention-disabled")
    return asyncio.create_task(_retention_loop(global_days), name="data-retention")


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
                session,
                company_id,
                kind=kind,
                global_default=global_default,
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


def _purge_orphan_camera_streams(
    streams_dir: str, referenced: set[str], cutoff: datetime
) -> int:
    """Orphan sweep under ``CAMERA_STREAMS_DIR/{company_id}/`` (VOD uploads)."""
    if not os.path.isdir(streams_dir):
        return 0
    deleted = 0
    cutoff_ts = cutoff.timestamp()
    for company_name in os.listdir(streams_dir):
        company_path = os.path.join(streams_dir, company_name)
        if not os.path.isdir(company_path):
            continue
        for name in os.listdir(company_path):
            rel = f"{company_name}/{name}".replace("\\", "/")
            if rel in referenced:
                continue
            path = os.path.join(company_path, name)
            if not os.path.isfile(path):
                continue
            try:
                if os.path.getmtime(path) < cutoff_ts:
                    os.remove(path)
                    deleted += 1
            except OSError as e:
                logger.error("Failed to delete orphan camera stream %s: %s", path, e)
    return deleted


def _camera_stream_rel_path(stream_url: str | None, streams_dir: str) -> str | None:
    if not stream_url:
        return None
    norm_url = stream_url.replace("\\", "/")
    norm_base = streams_dir.replace("\\", "/").rstrip("/")
    if norm_url.startswith(norm_base + "/"):
        return norm_url[len(norm_base) + 1 :]
    return None


def _floor_plan_filename(map_image_url: str | None) -> str | None:
    if not map_image_url or not map_image_url.startswith("/floor-plans/"):
        return None
    name = map_image_url[len("/floor-plans/") :]
    if "/" in name or "\\" in name or ".." in name:
        return None
    return name


def _camera_preview_filename(preview_image_url: str | None) -> str | None:
    if not preview_image_url or not preview_image_url.startswith("/camera-previews/"):
        return None
    name = preview_image_url[len("/camera-previews/") :]
    if "/" in name or "\\" in name or ".." in name:
        return None
    return name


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


def _export_disk_path(file_path: str | None) -> str | None:
    if not file_path or not file_path.startswith("/exports/"):
        return None
    rel = file_path[len("/exports/") :]
    if ".." in rel or rel.startswith("/") or "\\" in rel:
        return None
    base = resolve_writable_dir("EXPORTS_DIR")
    return os.path.join(base, rel.replace("/", os.sep))


def _export_rel_path(file_path: str | None) -> str | None:
    if not file_path or not file_path.startswith("/exports/"):
        return None
    rel = file_path[len("/exports/") :].replace("\\", "/")
    if ".." in rel or rel.startswith("/"):
        return None
    return rel


def _purge_orphan_exports(
    exports_dir: str, referenced: set[str], cutoff: datetime
) -> int:
    if not os.path.isdir(exports_dir):
        return 0
    deleted = 0
    cutoff_ts = cutoff.timestamp()
    for company_name in os.listdir(exports_dir):
        company_path = os.path.join(exports_dir, company_name)
        if not os.path.isdir(company_path):
            continue
        for name in os.listdir(company_path):
            rel = f"{company_name}/{name}".replace("\\", "/")
            if rel in referenced:
                continue
            path = os.path.join(company_path, name)
            if not os.path.isfile(path):
                continue
            try:
                if os.path.getmtime(path) < cutoff_ts:
                    os.remove(path)
                    deleted += 1
            except OSError as e:
                logger.error("Failed to delete orphan export %s: %s", path, e)
    return deleted


def _purge_playground_tree(playground_dir: str, cutoff: datetime) -> int:
    """Remove stale pending inputs and annotated JPEGs under PLAYGROUND_DIR."""
    if not os.path.isdir(playground_dir):
        return 0
    deleted = 0
    cutoff_ts = cutoff.timestamp()
    for root, _dirs, files in os.walk(playground_dir):
        for name in files:
            path = os.path.join(root, name)
            try:
                if os.path.getmtime(path) < cutoff_ts:
                    os.remove(path)
                    deleted += 1
            except OSError as e:
                logger.error("Failed to delete playground file %s: %s", path, e)
    return deleted


def _delete_snapshot_files(snapshot_url: str | None) -> None:
    remove_media_file(snapshot_disk_path(snapshot_url))
    remove_media_file(thumbnail_disk_path_for_snapshot(snapshot_url))


async def _collect_referenced_camera_streams(
    session: AsyncSession,
    streams_dir: str,
) -> set[str]:
    result = await session.execute(
        select(Camera.stream_url).where(
            Camera.protocol == "file",
            Camera.stream_url.isnot(None),
        )
    )
    refs: set[str] = set()
    for (stream_url,) in result.all():
        rel = _camera_stream_rel_path(stream_url, streams_dir)
        if rel:
            refs.add(rel.replace("\\", "/"))
    return refs


async def _collect_referenced_floor_plans(session: AsyncSession) -> set[str]:
    result = await session.execute(
        select(Location.map_image_url).where(Location.map_image_url.isnot(None))
    )
    refs: set[str] = set()
    for (map_url,) in result.all():
        fname = _floor_plan_filename(map_url)
        if fname:
            refs.add(fname)
    return refs


async def _collect_referenced_camera_previews(session: AsyncSession) -> set[str]:
    result = await session.execute(
        select(Camera.preview_image_url).where(Camera.preview_image_url.isnot(None))
    )
    refs: set[str] = set()
    for (preview_url,) in result.all():
        fname = _camera_preview_filename(preview_url)
        if fname:
            refs.add(fname)
    return refs


async def _collect_referenced_exports(session: AsyncSession) -> set[str]:
    result = await session.execute(
        select(DataExportJob.file_path).where(DataExportJob.file_path.isnot(None))
    )
    refs: set[str] = set()
    for (file_path,) in result.all():
        rel = _export_rel_path(file_path)
        if rel:
            refs.add(rel)
    return refs


async def _expire_export_jobs(
    session: AsyncSession,
    company_id: UUID,
    now: datetime,
    global_default: int,
) -> int:
    """Delete export artifacts past retention; keep job rows for audit."""
    exports_days = await get_effective_retention_days(
        session,
        company_id,
        kind="exports",
        global_default=global_default,
    )
    cutoff = now - timedelta(days=exports_days)
    rows = await session.execute(
        select(DataExportJob).where(
            DataExportJob.company_id == company_id,
            DataExportJob.created_at < cutoff,
            DataExportJob.file_path.isnot(None),
        )
    )
    cleared = 0
    for job in rows.scalars().all():
        remove_media_file(_export_disk_path(job.file_path))
        job.file_path = None
        cleared += 1
    return cleared


async def _expire_event_media(
    session: AsyncSession,
    company_id: UUID,
    now: datetime,
    global_default: int,
) -> tuple[int, int]:
    """Strip snapshot/clip URLs when media age exceeds per-kind retention."""
    snapshots_days = await get_effective_retention_days(
        session,
        company_id,
        kind="snapshots",
        global_default=global_default,
    )
    clips_days = await get_effective_retention_days(
        session,
        company_id,
        kind="clips",
        global_default=global_default,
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
    async with AsyncSessionLocal() as session:
        await run_retention_cleanup(session, global_default_days)


async def run_retention_cleanup(
    session: AsyncSession, global_default_days: int
) -> None:
    """One full retention pass on ``session`` (testable entry). ``_run_cleanup``
    wraps this with a fresh session for the background loop."""
    now = datetime.now(UTC)
    logger.info("Running retention cleanup at %s", now.isoformat())

    company_ids = list((await session.execute(select(Company.id))).scalars().all())

    deleted_recordings = 0
    deleted_events = 0
    stripped_snaps = 0
    stripped_clips = 0
    cleared_exports = 0

    for company_id in company_ids:
        events_days = await get_effective_retention_days(
            session,
            company_id,
            kind="events",
            global_default=global_default_days,
        )
        recordings_days = await get_effective_retention_days(
            session,
            company_id,
            kind="recordings",
            global_default=global_default_days,
        )

        snap_n, clip_n = await _expire_event_media(
            session,
            company_id,
            now,
            global_default_days,
        )
        stripped_snaps += snap_n
        stripped_clips += clip_n
        exp_n = await _expire_export_jobs(
            session,
            company_id,
            now,
            global_default_days,
        )
        cleared_exports += exp_n

        rec_cutoff = now - timedelta(days=recordings_days)
        evt_cutoff = now - timedelta(days=events_days)

        rec_stmt = select(VideoRecording).where(VideoRecording.created_at < rec_cutoff)
        rec_stmt = rec_stmt.where(VideoRecording.company_id == company_id)
        recordings = list((await session.execute(rec_stmt)).scalars().all())

        rec_n = 0
        for rec in recordings:
            remove_media_file(rec.file_path if rec.file_path else None)
            await session.delete(rec)
            rec_n += 1
        deleted_recordings += rec_n

        evt_stmt = select(Event).where(
            Event.created_at < evt_cutoff,
            Event.company_id == company_id,
        )
        events = list((await session.execute(evt_stmt)).scalars().all())

        evt_n = 0
        for evt in events:
            _delete_snapshot_files(evt.snapshot_url)
            remove_media_file(clip_disk_path(evt.clip_url))
            await session.delete(evt)
            evt_n += 1
        deleted_events += evt_n

        # Per-tenant audit of the destructive per-company work (PDPA:
        # "what was deleted for which tenant"). Orphan sweeps below act on
        # already-unreferenced files and need no per-tenant trail.
        if any((snap_n, clip_n, exp_n, rec_n, evt_n)):
            await audit_service.record(
                session,
                action="retention.cleanup",
                resource_type="retention",
                company_id=company_id,
                resource_id=str(company_id),
                detail={
                    "events_deleted": evt_n,
                    "recordings_deleted": rec_n,
                    "snapshots_stripped": snap_n,
                    "clips_stripped": clip_n,
                    "exports_cleared": exp_n,
                    "events_days": events_days,
                    "recordings_days": recordings_days,
                },
            )

    referenced_snaps, referenced_clips = await _collect_referenced_media(session)
    min_snap_days = await _min_retention_days(
        session,
        company_ids,
        kind="snapshots",
        global_default=global_default_days,
    )
    min_clip_days = await _min_retention_days(
        session,
        company_ids,
        kind="clips",
        global_default=global_default_days,
    )
    snap_orphan_cutoff = now - timedelta(days=min_snap_days)
    clip_orphan_cutoff = now - timedelta(days=min_clip_days)
    snapshots_dir = resolve_writable_dir("SNAPSHOTS_DIR")
    clips_dir = resolve_writable_dir("CLIPS_DIR")
    deleted_orphan_snaps = _purge_orphan_dir(
        snapshots_dir,
        referenced_snaps,
        snap_orphan_cutoff,
    )
    deleted_orphan_clips = _purge_orphan_dir(
        clips_dir,
        referenced_clips,
        clip_orphan_cutoff,
    )

    min_playground_days = await _min_retention_days(
        session,
        company_ids,
        kind="playground",
        global_default=global_default_days,
    )
    min_exports_days = await _min_retention_days(
        session,
        company_ids,
        kind="exports",
        global_default=global_default_days,
    )
    playground_dir = resolve_writable_dir("PLAYGROUND_DIR")
    exports_dir = resolve_writable_dir("EXPORTS_DIR")
    referenced_exports = await _collect_referenced_exports(session)
    deleted_playground = _purge_playground_tree(
        playground_dir,
        now - timedelta(days=min_playground_days),
    )
    deleted_orphan_exports = _purge_orphan_exports(
        exports_dir,
        referenced_exports,
        now - timedelta(days=min_exports_days),
    )

    min_streams_days = await _min_retention_days(
        session,
        company_ids,
        kind="camera_streams",
        global_default=global_default_days,
    )
    min_floor_days = await _min_retention_days(
        session,
        company_ids,
        kind="floor_plans",
        global_default=global_default_days,
    )
    streams_dir = resolve_writable_dir("CAMERA_STREAMS_DIR")
    floor_plans_dir = resolve_writable_dir("FLOOR_PLAN_DIR")
    referenced_streams = await _collect_referenced_camera_streams(session, streams_dir)
    referenced_floor_plans = await _collect_referenced_floor_plans(session)
    deleted_orphan_streams = _purge_orphan_camera_streams(
        streams_dir,
        referenced_streams,
        now - timedelta(days=min_streams_days),
    )
    deleted_orphan_floor_plans = _purge_orphan_dir(
        floor_plans_dir,
        referenced_floor_plans,
        now - timedelta(days=min_floor_days),
    )

    # camera_previews: orphan-only (reuse snapshots_days). Never delete a file
    # still referenced by cameras.preview_image_url. Datasets are intentionally
    # excluded — live training assets must not be age-deleted.
    min_preview_days = await _min_retention_days(
        session,
        company_ids,
        kind="snapshots",
        global_default=global_default_days,
    )
    previews_dir = resolve_writable_dir("CAMERA_PREVIEW_DIR")
    referenced_previews = await _collect_referenced_camera_previews(session)
    deleted_orphan_previews = _purge_orphan_dir(
        previews_dir,
        referenced_previews,
        now - timedelta(days=min_preview_days),
    )

    changed = any(
        (
            deleted_recordings,
            deleted_events,
            stripped_snaps,
            stripped_clips,
            cleared_exports,
            deleted_orphan_snaps,
            deleted_orphan_clips,
            deleted_playground,
            deleted_orphan_exports,
            deleted_orphan_streams,
            deleted_orphan_floor_plans,
            deleted_orphan_previews,
        )
    )
    if changed:
        await session.commit()
        logger.info(
            "Retention cleanup finished. recordings=%d events=%d "
            "stripped_snaps=%d stripped_clips=%d cleared_exports=%d "
            "orphan_snaps=%d orphan_clips=%d playground=%d orphan_exports=%d "
            "orphan_streams=%d orphan_floor_plans=%d orphan_previews=%d",
            deleted_recordings,
            deleted_events,
            stripped_snaps,
            stripped_clips,
            cleared_exports,
            deleted_orphan_snaps,
            deleted_orphan_clips,
            deleted_playground,
            deleted_orphan_exports,
            deleted_orphan_streams,
            deleted_orphan_floor_plans,
            deleted_orphan_previews,
        )
    else:
        logger.info("Retention cleanup finished. No data needed deletion.")


# Re-export for tests (avoid importing private names via string lookup).
collect_referenced_media = _collect_referenced_media
purge_orphan_dir = _purge_orphan_dir
purge_playground_tree = _purge_playground_tree
purge_orphan_exports = _purge_orphan_exports
purge_orphan_camera_streams = _purge_orphan_camera_streams
export_disk_path = _export_disk_path
floor_plan_filename = _floor_plan_filename
camera_preview_filename = _camera_preview_filename
