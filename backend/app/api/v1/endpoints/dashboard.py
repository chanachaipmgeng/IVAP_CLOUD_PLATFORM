"""Dashboard analytics endpoints — aggregated stats for the tenant dashboard."""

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


@router.get("/summary")
async def get_summary(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    """Aggregate counts: total events, pending, cameras, pipelines (active)."""
    cid = _resolve(current_user, company_id)

    event_q = select(func.count()).select_from(Event)
    pending_q = select(func.count()).select_from(Event).where(Event.status == "pending")
    camera_q = select(func.count()).select_from(Camera).where(Camera.is_active == True)  # noqa: E712
    pipeline_q = select(func.count()).select_from(Pipeline).where(Pipeline.status == "running")

    if cid is not None:
        event_q = event_q.where(Event.company_id == cid)
        pending_q = pending_q.where(Event.company_id == cid)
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
    days: int = Query(default=7, ge=1, le=90),
):
    """Event count per day for the last N days."""
    cid = _resolve(current_user, company_id)
    since = datetime.now(timezone.utc) - timedelta(days=days)

    date_col = cast(Event.created_at, Date)
    query = (
        select(date_col.label("date"), func.count().label("count"))
        .where(Event.created_at >= since)
    )
    if cid is not None:
        query = query.where(Event.company_id == cid)

    query = query.group_by(date_col).order_by(date_col)
    rows = (await db.execute(query)).all()

    return [{"date": str(r.date), "count": r.count} for r in rows]


@router.get("/events-by-type")
async def events_by_type(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
    days: int = Query(default=30, ge=1, le=90),
):
    """Event breakdown by event_type."""
    cid = _resolve(current_user, company_id)
    since = datetime.now(timezone.utc) - timedelta(days=days)

    query = (
        select(Event.event_type, func.count().label("count"))
        .where(Event.created_at >= since)
    )
    if cid is not None:
        query = query.where(Event.company_id == cid)

    query = query.group_by(Event.event_type).order_by(func.count().desc())
    rows = (await db.execute(query)).all()

    return [{"event_type": r.event_type, "count": r.count} for r in rows]


@router.get("/events-by-status")
async def events_by_status(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    """Event count by status (pending, handled, dismissed)."""
    cid = _resolve(current_user, company_id)

    query = select(Event.status, func.count().label("count"))
    if cid is not None:
        query = query.where(Event.company_id == cid)

    query = query.group_by(Event.status)
    rows = (await db.execute(query)).all()

    return [{"status": r.status, "count": r.count} for r in rows]
