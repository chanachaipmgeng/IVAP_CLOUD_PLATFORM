"""Dashboard analytics endpoints — aggregated stats for the tenant dashboard and analytics."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import case, cast, func, select, Date
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUser, DBSession
from app.models.event import Event
from app.models.user import User, UserRole
from app.models.vision import Camera, Pipeline

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def _resolve(user: User, company_id: UUID | None = None) -> UUID | None:
    if user.role == UserRole.SUPERADMIN:
        return company_id
    return user.company_id


def _apply_event_filters(
    query, 
    cid: UUID | None, 
    start_date: datetime | None, 
    end_date: datetime | None, 
    pipeline_id: UUID | None, 
    camera_id: UUID | None
):
    if cid is not None:
        query = query.where(Event.company_id == cid)
    if start_date is not None:
        query = query.where(Event.created_at >= start_date)
    if end_date is not None:
        query = query.where(Event.created_at <= end_date)
    if pipeline_id is not None:
        query = query.where(Event.pipeline_id == pipeline_id)
    if camera_id is not None:
        query = query.where(Event.camera_id == camera_id)
    return query


@router.get("/summary")
async def get_summary(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    pipeline_id: UUID | None = Query(default=None),
    camera_id: UUID | None = Query(default=None),
):
    """Aggregate counts: total events, pending, cameras, pipelines (active)."""
    cid = _resolve(current_user, company_id)

    event_q = select(func.count()).select_from(Event)
    event_q = _apply_event_filters(event_q, cid, start_date, end_date, pipeline_id, camera_id)
    
    pending_q = select(func.count()).select_from(Event).where(Event.status == "pending")
    pending_q = _apply_event_filters(pending_q, cid, start_date, end_date, pipeline_id, camera_id)

    camera_q = select(func.count()).select_from(Camera).where(Camera.is_active == True)  # noqa: E712
    pipeline_q = select(func.count()).select_from(Pipeline).where(Pipeline.status == "running")

    if cid is not None:
        camera_q = camera_q.where(Camera.company_id == cid)
        pipeline_q = pipeline_q.filter(
            Pipeline.camera.has(Camera.company_id == cid)
        )

    total_events = (await db.execute(event_q)).scalar_one()
    pending_events = (await db.execute(pending_q)).scalar_one()
    active_cameras = (await db.execute(camera_q)).scalar_one()
    running_pipelines = (await db.execute(pipeline_q)).scalar_one()

    return {
        "total_events": total_events,
        "pending_events": pending_events,
        "active_cameras": active_cameras,
        "running_pipelines": running_pipelines,
    }


@router.get("/events-by-day")
async def events_by_day(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
    days: int | None = Query(default=None, ge=1, le=365),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    pipeline_id: UUID | None = Query(default=None),
    camera_id: UUID | None = Query(default=None),
):
    """Event count per day for the last N days or custom date range."""
    cid = _resolve(current_user, company_id)
    
    if start_date is None and days is not None:
        start_date = datetime.now(timezone.utc) - timedelta(days=days)
    elif start_date is None and days is None:
        # fallback if neither provided
        start_date = datetime.now(timezone.utc) - timedelta(days=7)

    date_col = cast(Event.created_at, Date)
    query = select(date_col.label("date"), func.count().label("count"))
    query = _apply_event_filters(query, cid, start_date, end_date, pipeline_id, camera_id)
    query = query.group_by(date_col).order_by(date_col)
    
    rows = (await db.execute(query)).all()

    return [{"date": str(r.date), "count": r.count} for r in rows]


@router.get("/events-by-type")
async def events_by_type(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
    days: int | None = Query(default=None, ge=1, le=365),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    pipeline_id: UUID | None = Query(default=None),
    camera_id: UUID | None = Query(default=None),
):
    """Event breakdown by event_type."""
    cid = _resolve(current_user, company_id)
    
    if start_date is None and days is not None:
        start_date = datetime.now(timezone.utc) - timedelta(days=days)
    elif start_date is None and days is None:
        start_date = datetime.now(timezone.utc) - timedelta(days=30)

    query = select(Event.event_type, func.count().label("count"))
    query = _apply_event_filters(query, cid, start_date, end_date, pipeline_id, camera_id)
    query = query.group_by(Event.event_type).order_by(func.count().desc())
    
    rows = (await db.execute(query)).all()

    return [{"event_type": r.event_type, "count": r.count} for r in rows]


@router.get("/events-by-status")
async def events_by_status(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    pipeline_id: UUID | None = Query(default=None),
    camera_id: UUID | None = Query(default=None),
):
    """Event count by status (pending, handled, dismissed)."""
    cid = _resolve(current_user, company_id)

    query = select(Event.status, func.count().label("count"))
    query = _apply_event_filters(query, cid, start_date, end_date, pipeline_id, camera_id)
    query = query.group_by(Event.status)
    
    rows = (await db.execute(query)).all()

    return [{"status": r.status, "count": r.count} for r in rows]
