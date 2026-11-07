from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import case, delete, func, not_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Select

from app.core.exceptions import BadRequestException, NotFoundException
from app.models.event import Event
from app.models.event_feedback import EventFeedback
from app.models.user import User
from app.models.vision import AIModel, Camera, Pipeline, VideoRecording
from app.schemas.event_schema import EventCreate, EventResponse, EventSummaryCounts
from app.utils.event_media import clip_disk_path, remove_media_file, snapshot_disk_path
from app.utils.snapshot_thumbnails import (
    thumbnail_disk_path_for_snapshot,
    thumbnail_url_for_snapshot,
)

MAX_BULK_DELETE_IDS = 500
_FILTER_DELETE_BATCH = 500


async def create_event(db: AsyncSession, data: EventCreate) -> Event:
    event = Event(
        pipeline_id=data.pipeline_id,
        camera_id=data.camera_id,
        company_id=data.company_id,
        event_type=data.event_type,
        payload=data.payload,
        snapshot_url=data.snapshot_url,
        clip_url=data.clip_url,
        confidence=data.confidence,
        ai_model_version_id=data.ai_model_version_id,
        dedup_key=data.dedup_key,
        severity=data.severity or "info",
        assigned_to=data.assigned_to,
        sla_due_at=data.sla_due_at,
    )
    db.add(event)
    await db.flush()

    if data.company_id is not None:
        from app.services import usage_metering_service

        await usage_metering_service.record_events(db, data.company_id, 1)

    if event.clip_url and event.camera_id:
        import os

        size_bytes = None
        clips_dir = os.environ.get("CLIPS_DIR", "/app/clips")

        # Determine actual file path on disk to get size
        if event.clip_url.startswith("/clips/"):
            rel_path = event.clip_url.replace("/clips/", "", 1)
            disk_path = os.path.join(clips_dir, rel_path)
            try:
                if os.path.exists(disk_path):
                    size_bytes = os.path.getsize(disk_path)
            except Exception:
                pass

        # Parse time from filename if possible, otherwise leave empty
        start_time_str = None
        try:
            filename = event.clip_url.rsplit("/", 1)[-1]
            t_str = filename.split(".")[0].replace("_", ":")
            if len(t_str) == 8:
                start_time_str = t_str
        except Exception:
            pass

        recording = VideoRecording(
            camera_id=event.camera_id,
            company_id=event.company_id,
            pipeline_id=event.pipeline_id,
            file_path=event.clip_url,
            start_time=start_time_str,
            size_bytes=size_bytes,
            recording_type="event",
        )
        db.add(recording)
        await db.flush()

    await db.refresh(event)
    return event


async def create_events_bulk(
    db: AsyncSession, data_list: list[EventCreate]
) -> list[Event]:
    events = [
        Event(
            pipeline_id=data.pipeline_id,
            camera_id=data.camera_id,
            company_id=data.company_id,
            event_type=data.event_type,
            payload=data.payload,
            snapshot_url=data.snapshot_url,
            clip_url=data.clip_url,
            confidence=data.confidence,
            ai_model_version_id=data.ai_model_version_id,
            dedup_key=data.dedup_key,
            severity=data.severity or "info",
            assigned_to=data.assigned_to,
            sla_due_at=data.sla_due_at,
        )
        for data in data_list
    ]
    db.add_all(events)
    await db.flush()

    recordings = []
    import os

    clips_dir = os.environ.get("CLIPS_DIR", "/app/clips")
    for event in events:
        if event.clip_url and event.camera_id:
            size_bytes = None
            if event.clip_url.startswith("/clips/"):
                rel_path = event.clip_url.replace("/clips/", "", 1)
                disk_path = os.path.join(clips_dir, rel_path)
                try:
                    if os.path.exists(disk_path):
                        size_bytes = os.path.getsize(disk_path)
                except Exception:
                    pass

            start_time_str = None
            try:
                filename = event.clip_url.rsplit("/", 1)[-1]
                t_str = filename.split(".")[0].replace("_", ":")
                if len(t_str) == 8:
                    start_time_str = t_str
            except Exception:
                pass

            recordings.append(
                VideoRecording(
                    camera_id=event.camera_id,
                    company_id=event.company_id,
                    pipeline_id=event.pipeline_id,
                    file_path=event.clip_url,
                    start_time=start_time_str,
                    size_bytes=size_bytes,
                    recording_type="event",
                )
            )

    if recordings:
        db.add_all(recordings)
        await db.flush()

    from collections import Counter

    from app.services import usage_metering_service

    by_company = Counter(e.company_id for e in events if e.company_id is not None)
    for cid, n in by_company.items():
        await usage_metering_service.record_events(db, cid, n)

    return events


def _pipeline_label(camera_name: str | None, model_name: str | None) -> str:
    cam = (camera_name or "").strip() or "Camera"
    mod = (model_name or "").strip() or "Model"
    return f"{cam} → {mod}"


def event_to_response(
    event: Event,
    *,
    camera_name: str | None = None,
    model_name: str | None = None,
    handled_by_name: str | None = None,
) -> EventResponse:
    return EventResponse(
        id=event.id,
        pipeline_id=event.pipeline_id,
        camera_id=event.camera_id,
        company_id=event.company_id,
        event_type=event.event_type,
        payload=event.payload,
        snapshot_url=event.snapshot_url,
        clip_url=event.clip_url,
        confidence=event.confidence,
        status=event.status,
        handled_by=event.handled_by,
        handled_at=event.handled_at,
        created_at=event.created_at,
        camera_name=camera_name,
        pipeline_label=_pipeline_label(camera_name, model_name),
        handled_by_name=handled_by_name,
        snapshot_thumbnail_url=thumbnail_url_for_snapshot(event.snapshot_url),
    )


async def get_event(db: AsyncSession, event_id: UUID, company_id: UUID | None) -> Event:
    stmt = select(Event).where(Event.id == event_id)
    if company_id is not None:
        stmt = stmt.where(Event.company_id == company_id)
    result = await db.execute(stmt)
    event = result.scalar_one_or_none()
    if event is None:
        raise NotFoundException(detail="Event not found")
    return event


async def get_event_response(
    db: AsyncSession, event_id: UUID, company_id: UUID | None
) -> EventResponse:
    stmt = (
        select(
            Event,
            Camera.name.label("camera_name"),
            AIModel.name.label("model_name"),
            User.full_name.label("handled_by_name"),
        )
        .join(Pipeline, Event.pipeline_id == Pipeline.id)
        .join(AIModel, Pipeline.model_id == AIModel.id)
        .outerjoin(Camera, Event.camera_id == Camera.id)
        .outerjoin(User, Event.handled_by == User.id)
        .where(Event.id == event_id)
    )
    if company_id is not None:
        stmt = stmt.where(Event.company_id == company_id)
    row = (await db.execute(stmt)).one_or_none()
    if row is None:
        raise NotFoundException(detail="Event not found")
    ev, cam_name, mdl_name, handler_name = row
    return event_to_response(
        ev,
        camera_name=cam_name,
        model_name=mdl_name,
        handled_by_name=handler_name,
    )


async def handle_event(
    db: AsyncSession,
    event_id: UUID,
    company_id: UUID | None,
    status: str,
    user: User,
) -> EventResponse:
    event = await get_event(db, event_id, company_id)
    event.status = status
    event.handled_by = user.id
    event.handled_at = datetime.now(UTC)
    await db.flush()
    await db.refresh(event)
    return await get_event_response(db, event_id, company_id)


def _apply_event_list_filters(
    query: Select,
    *,
    company_id: UUID | None,
    pipeline_id: UUID | None = None,
    camera_id: UUID | None = None,
    event_type: str | None = None,
    status: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    q: str | None = None,
) -> Select:
    if company_id is not None:
        query = query.where(Event.company_id == company_id)
    query = query.where(not_(Event.event_type.startswith("PIPELINE_")))
    if camera_id:
        query = query.where(Event.camera_id == camera_id)
    if pipeline_id:
        query = query.where(Event.pipeline_id == pipeline_id)
    if event_type:
        query = query.where(Event.event_type == event_type)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.where(
            or_(Event.event_type.ilike(term), Event.payload_text.ilike(term))
        )
    if status:
        query = query.where(Event.status == status)
    if start_date:
        query = query.where(Event.created_at >= start_date)
    if end_date:
        query = query.where(Event.created_at <= end_date)
    return query


async def events_status_summary(
    db: AsyncSession,
    company_id: UUID | None,
    pipeline_id: UUID | None = None,
    camera_id: UUID | None = None,
    event_type: str | None = None,
    status: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    q: str | None = None,
) -> EventSummaryCounts:
    """Count by status for current filters (ignores pagination)."""
    base = _apply_event_list_filters(
        select(Event.status, func.count()).select_from(Event),
        company_id=company_id,
        pipeline_id=pipeline_id,
        camera_id=camera_id,
        event_type=event_type,
        status=status,
        start_date=start_date,
        end_date=end_date,
        q=q,
    )
    rows = await db.execute(base.group_by(Event.status))
    counts = {str(st): int(n) for st, n in rows.all()}
    pending = counts.get("pending", 0)
    handled = counts.get("handled", 0)
    dismissed = counts.get("dismissed", 0)
    total = (
        pending
        + handled
        + dismissed
        + sum(
            v for k, v in counts.items() if k not in ("pending", "handled", "dismissed")
        )
    )
    return EventSummaryCounts(
        total=total,
        pending=pending,
        handled=handled,
        dismissed=dismissed,
    )


async def list_events(
    db: AsyncSession,
    company_id: UUID | None,
    pipeline_id: UUID | None = None,
    camera_id: UUID | None = None,
    event_type: str | None = None,
    status: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    q: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[EventResponse], int, EventSummaryCounts]:
    filter_kwargs = dict(
        company_id=company_id,
        pipeline_id=pipeline_id,
        camera_id=camera_id,
        event_type=event_type,
        status=status,
        start_date=start_date,
        end_date=end_date,
        q=q,
    )
    summary = await events_status_summary(db, **filter_kwargs)

    query = _apply_event_list_filters(
        select(
            Event,
            Camera.name.label("camera_name"),
            AIModel.name.label("model_name"),
            User.full_name.label("handled_by_name"),
        )
        .join(Pipeline, Event.pipeline_id == Pipeline.id)
        .join(AIModel, Pipeline.model_id == AIModel.id)
        .outerjoin(Camera, Event.camera_id == Camera.id)
        .outerjoin(User, Event.handled_by == User.id),
        **filter_kwargs,
    )

    # `summary` already counts the whole filtered set grouped by status, so its
    # total equals a separate COUNT(*) over the identical filters — reuse it and
    # skip a redundant full-table count on this hot NOC endpoint.
    total = summary.total

    result = await db.execute(
        query.order_by(Event.created_at.desc()).offset(skip).limit(limit)
    )
    items = [
        event_to_response(
            ev,
            camera_name=cam_name,
            model_name=mdl_name,
            handled_by_name=handler_name,
        )
        for ev, cam_name, mdl_name, handler_name in result.all()
    ]
    return items, total, summary


async def _delete_events_batch(
    db: AsyncSession,
    events: list[Event],
    *,
    company_id: UUID | None,
    delete_media: bool,
) -> tuple[int, int]:
    if not events:
        return 0, 0

    ids = [e.id for e in events]
    clip_urls = {e.clip_url for e in events if e.clip_url}

    fb_stmt = delete(EventFeedback).where(EventFeedback.event_id.in_(ids))
    if company_id is not None:
        fb_stmt = fb_stmt.where(EventFeedback.company_id == company_id)
    await db.execute(fb_stmt)

    if clip_urls:
        rec_stmt = delete(VideoRecording).where(VideoRecording.file_path.in_(clip_urls))
        if company_id is not None:
            rec_stmt = rec_stmt.where(VideoRecording.company_id == company_id)
        rec_stmt = rec_stmt.where(VideoRecording.recording_type == "event")
        await db.execute(rec_stmt)

    ev_stmt = delete(Event).where(Event.id.in_(ids))
    if company_id is not None:
        ev_stmt = ev_stmt.where(Event.company_id == company_id)
    result = await db.execute(ev_stmt)
    deleted = int(result.rowcount or 0)

    media_removed = 0
    if delete_media:
        seen_paths: set[str] = set()
        for ev in events:
            paths = (
                snapshot_disk_path(ev.snapshot_url),
                thumbnail_disk_path_for_snapshot(ev.snapshot_url),
                clip_disk_path(ev.clip_url),
            )
            for disk in paths:
                if disk and disk not in seen_paths:
                    seen_paths.add(disk)
                    if remove_media_file(disk):
                        media_removed += 1

    await db.flush()
    return deleted, media_removed


async def bulk_delete_events(
    db: AsyncSession,
    company_id: UUID | None,
    *,
    event_ids: list[UUID] | None = None,
    pipeline_id: UUID | None = None,
    camera_id: UUID | None = None,
    event_type: str | None = None,
    status: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    q: str | None = None,
    delete_media: bool = True,
) -> tuple[int, int]:
    """Delete events (+ feedback, event clips in playback index, media files)."""
    total_deleted = 0
    total_media = 0

    if event_ids:
        if len(event_ids) > MAX_BULK_DELETE_IDS:
            raise BadRequestException(
                detail=f"At most {MAX_BULK_DELETE_IDS} event_ids per request",
            )
        stmt = select(Event).where(Event.id.in_(event_ids))
        if company_id is not None:
            stmt = stmt.where(Event.company_id == company_id)
        stmt = stmt.where(not_(Event.event_type.startswith("PIPELINE_")))
        result = await db.execute(stmt)
        rows = list(result.scalars().all())
        if len(rows) != len(set(event_ids)):
            raise BadRequestException(
                detail="One or more events were not found for this tenant"
            )
        d, m = await _delete_events_batch(
            db, rows, company_id=company_id, delete_media=delete_media
        )
        await db.commit()
        return d, m

    if start_date is None and end_date is None:
        raise BadRequestException(
            detail="Provide event_ids or a start_date/end_date range for filter-based delete",
        )

    while True:
        query = _apply_event_list_filters(
            select(Event),
            company_id=company_id,
            pipeline_id=pipeline_id,
            camera_id=camera_id,
            event_type=event_type,
            status=status,
            start_date=start_date,
            end_date=end_date,
            q=q,
        )
        result = await db.execute(
            query.order_by(Event.created_at.asc()).limit(_FILTER_DELETE_BATCH)
        )
        batch = list(result.scalars().all())
        if not batch:
            break
        d, m = await _delete_events_batch(
            db, batch, company_id=company_id, delete_media=delete_media
        )
        total_deleted += d
        total_media += m
        await db.commit()
        if len(batch) < _FILTER_DELETE_BATCH:
            break

    return total_deleted, total_media


async def count_pending_events(db: AsyncSession, company_id: UUID | None) -> int:
    stmt = (
        select(func.count())
        .select_from(Event)
        .where(
            Event.status == "pending",
            not_(Event.event_type.startswith("PIPELINE_")),
        )
    )
    if company_id is not None:
        stmt = stmt.where(Event.company_id == company_id)
    result = await db.execute(stmt)
    return result.scalar_one()


_CRITICAL_SEVERITIES = ("critical", "error")
_WARNING_SEVERITIES = ("warning", "warn")


async def get_event_stats_by_camera(
    db: AsyncSession, company_id: UUID | None, *, hours: int = 24
) -> list[dict]:
    """Per-camera event counts (severity buckets) over the last ``hours`` —
    powers Command Center risk zones and camera badges."""
    from datetime import timedelta

    since = datetime.now(UTC) - timedelta(hours=hours)
    critical_expr = func.sum(
        case(
            (
                func.lower(func.coalesce(Event.severity, "info")).in_(
                    _CRITICAL_SEVERITIES
                ),
                1,
            ),
            else_=0,
        )
    )
    warning_expr = func.sum(
        case(
            (
                func.lower(func.coalesce(Event.severity, "info")).in_(
                    _WARNING_SEVERITIES
                ),
                1,
            ),
            else_=0,
        )
    )
    pending_expr = func.sum(case((Event.status == "pending", 1), else_=0))
    stmt = (
        select(
            Event.camera_id,
            func.count().label("total"),
            critical_expr.label("critical"),
            warning_expr.label("warning"),
            pending_expr.label("pending"),
            func.max(Event.created_at).label("last_event_at"),
        )
        .where(
            Event.camera_id.is_not(None),
            Event.created_at >= since,
            not_(Event.event_type.startswith("PIPELINE_")),
        )
        .group_by(Event.camera_id)
    )
    if company_id is not None:
        stmt = stmt.where(Event.company_id == company_id)
    result = await db.execute(stmt)
    rows = []
    for row in result.all():
        total = int(row.total or 0)
        critical = int(row.critical or 0)
        warning = int(row.warning or 0)
        rows.append(
            {
                "camera_id": row.camera_id,
                "total": total,
                "critical": critical,
                "warning": warning,
                "info": max(0, total - critical - warning),
                "pending": int(row.pending or 0),
                "last_event_at": row.last_event_at,
            }
        )
    return rows


async def bulk_handle_events(
    db: AsyncSession,
    event_ids: list[UUID],
    status: str,
    company_id: UUID | None,
    user: User,
) -> int:
    """อัปเดต status ของ events หลายรายการพร้อมกัน — คืนจำนวน rows ที่อัปเดต."""
    if not event_ids:
        return 0
    stmt = (
        update(Event)
        .where(Event.id.in_(event_ids))
        .where(Event.status == "pending")  # เฉพาะ pending เท่านั้น
        .values(
            status=status,
            handled_by=user.id,
            handled_at=datetime.now(UTC),
        )
    )
    if company_id is not None:
        stmt = stmt.where(Event.company_id == company_id)
    result = await db.execute(stmt)
    await db.flush()
    return result.rowcount  # type: ignore[return-value]
