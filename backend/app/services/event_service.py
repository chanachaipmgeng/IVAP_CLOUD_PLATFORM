from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, or_, select, not_, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException
from app.models.event import Event
from app.models.user import User
from app.models.vision import VideoRecording
from app.schemas.event_schema import EventCreate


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
    )
    db.add(event)
    await db.flush()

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
            recording_type="event"
        )
        db.add(recording)
        await db.flush()

    await db.refresh(event)
    return event


async def create_events_bulk(db: AsyncSession, data_list: list[EventCreate]) -> list[Event]:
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
        ) for data in data_list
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
                
            recordings.append(VideoRecording(
                camera_id=event.camera_id,
                company_id=event.company_id,
                pipeline_id=event.pipeline_id,
                file_path=event.clip_url,
                start_time=start_time_str,
                size_bytes=size_bytes,
                recording_type="event"
            ))
            
    if recordings:
        db.add_all(recordings)
        await db.flush()

    return events


async def get_event(db: AsyncSession, event_id: UUID, company_id: UUID | None) -> Event:
    stmt = select(Event).where(Event.id == event_id)
    if company_id is not None:
        stmt = stmt.where(Event.company_id == company_id)
    result = await db.execute(stmt)
    event = result.scalar_one_or_none()
    if event is None:
        raise NotFoundException(detail="Event not found")
    return event


async def handle_event(
    db: AsyncSession,
    event_id: UUID,
    company_id: UUID | None,
    status: str,
    user: User,
) -> Event:
    event = await get_event(db, event_id, company_id)
    event.status = status
    event.handled_by = user.id
    event.handled_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(event)
    return event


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
) -> tuple[list[Event], int]:
    query = select(Event)
    count_query = select(func.count()).select_from(Event)

    if company_id is not None:
        query = query.where(Event.company_id == company_id)
        count_query = count_query.where(Event.company_id == company_id)

    # ซ่อนสถานะไปป์ไลน์จาก UI (แถวเก่าที่เคยถูกบันทึกก่อนมีกฎนี้)
    query = query.where(not_(Event.event_type.startswith("PIPELINE_")))
    count_query = count_query.where(not_(Event.event_type.startswith("PIPELINE_")))

    if camera_id:
        query = query.where(Event.camera_id == camera_id)
        count_query = count_query.where(Event.camera_id == camera_id)
    if pipeline_id:
        query = query.where(Event.pipeline_id == pipeline_id)
        count_query = count_query.where(Event.pipeline_id == pipeline_id)
    if event_type:
        query = query.where(Event.event_type == event_type)
        count_query = count_query.where(Event.event_type == event_type)
    if q and q.strip():
        term = f"%{q.strip()}%"
        kw = or_(Event.event_type.ilike(term), Event.payload_text.ilike(term))
        query = query.where(kw)
        count_query = count_query.where(kw)
    if status:
        query = query.where(Event.status == status)
        count_query = count_query.where(Event.status == status)
    if start_date:
        query = query.where(Event.created_at >= start_date)
        count_query = count_query.where(Event.created_at >= start_date)
    if end_date:
        query = query.where(Event.created_at <= end_date)
        count_query = count_query.where(Event.created_at <= end_date)

    count_result = await db.execute(count_query)
    total = count_result.scalar_one()

    result = await db.execute(
        query.order_by(Event.created_at.desc()).offset(skip).limit(limit)
    )
    events = list(result.scalars().all())
    return events, total


async def count_pending_events(db: AsyncSession, company_id: UUID | None) -> int:
    stmt = select(func.count()).select_from(Event).where(
        Event.status == "pending",
        not_(Event.event_type.startswith("PIPELINE_")),
    )
    if company_id is not None:
        stmt = stmt.where(Event.company_id == company_id)
    result = await db.execute(stmt)
    return result.scalar_one()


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
            handled_at=datetime.now(timezone.utc),
        )
    )
    if company_id is not None:
        stmt = stmt.where(Event.company_id == company_id)
    result = await db.execute(stmt)
    await db.flush()
    return result.rowcount  # type: ignore[return-value]
