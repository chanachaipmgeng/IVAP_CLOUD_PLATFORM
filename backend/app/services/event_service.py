from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException
from app.models.event import Event
from app.schemas.event_schema import EventCreate


async def create_event(db: AsyncSession, data: EventCreate) -> Event:
    event = Event(
        pipeline_id=data.pipeline_id,
        company_id=data.company_id,
        event_type=data.event_type,
        payload=data.payload,
        snapshot_url=data.snapshot_url,
        confidence=data.confidence,
    )
    db.add(event)
    await db.flush()
    await db.refresh(event)
    return event


async def get_event(db: AsyncSession, event_id: UUID, company_id: UUID) -> Event:
    result = await db.execute(
        select(Event).where(Event.id == event_id, Event.company_id == company_id)
    )
    event = result.scalar_one_or_none()
    if event is None:
        raise NotFoundException(detail="Event not found")
    return event


async def list_events(
    db: AsyncSession,
    company_id: UUID,
    pipeline_id: UUID | None = None,
    event_type: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[Event], int]:
    query = select(Event).where(Event.company_id == company_id)
    count_query = select(func.count()).select_from(Event).where(
        Event.company_id == company_id
    )

    if pipeline_id:
        query = query.where(Event.pipeline_id == pipeline_id)
        count_query = count_query.where(Event.pipeline_id == pipeline_id)

    if event_type:
        query = query.where(Event.event_type == event_type)
        count_query = count_query.where(Event.event_type == event_type)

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
