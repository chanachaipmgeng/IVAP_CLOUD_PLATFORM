from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import CurrentUser, DBSession, require_role
from app.models.user import User, UserRole
from app.schemas.event_schema import (
    BulkHandleRequest,
    BulkHandleResponse,
    EventHandleRequest,
    EventListResponse,
    EventResponse,
)
from app.services import event_service

router = APIRouter(prefix="/events", tags=["Events"])


def _resolve(user: User, company_id: UUID | None = None) -> UUID | None:
    if user.role == UserRole.SUPERADMIN:
        return company_id
    return user.company_id  # type: ignore[return-value]


@router.get("", response_model=EventListResponse)
async def list_events(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
    pipeline_id: UUID | None = Query(default=None),
    camera_id: UUID | None = Query(default=None, description="Filter by camera UUID"),
    event_type: str | None = Query(default=None),
    status: str | None = Query(default=None),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    q: str | None = Query(default=None, description="Keyword: matches event_type or payload (JSON) text"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
):
    resolved = _resolve(current_user, company_id)
    events, total = await event_service.list_events(
        db,
        company_id=resolved,
        pipeline_id=pipeline_id,
        camera_id=camera_id,
        event_type=event_type,
        status=status,
        start_date=start_date,
        end_date=end_date,
        q=q,
        skip=skip,
        limit=limit,
    )
    return EventListResponse(items=events, total=total)


@router.get("/faces", response_model=EventListResponse)
async def list_face_events(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
    pipeline_id: UUID | None = Query(default=None),
    camera_id: UUID | None = Query(default=None, description="Filter by camera UUID"),
    status: str | None = Query(default=None),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    q: str | None = Query(default=None, description="Keyword: matches event_type or payload text"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
):
    """Face recognition events (both known and unknown faces)."""
    resolved = _resolve(current_user, company_id)
    events, total = await event_service.list_events(
        db,
        company_id=resolved,
        pipeline_id=pipeline_id,
        camera_id=camera_id,
        event_type="face_recognition",
        status=status,
        start_date=start_date,
        end_date=end_date,
        q=q,
        skip=skip,
        limit=limit,
    )
    return EventListResponse(items=events, total=total)


@router.get("/pending-count")
async def get_pending_count(db: DBSession, current_user: CurrentUser):
    resolved = _resolve(current_user)
    count = await event_service.count_pending_events(db, resolved)
    return {"count": count}


@router.post("/bulk-handle", response_model=BulkHandleResponse)
async def bulk_handle_events(
    data: BulkHandleRequest,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = Query(default=None),
):
    """Bulk update status ของ events หลายรายการพร้อมกัน (เฉพาะ pending events เท่านั้น)."""
    resolved = _resolve(current_user, company_id)
    updated = await event_service.bulk_handle_events(
        db, data.event_ids, data.status, resolved, current_user,
    )
    return BulkHandleResponse(updated=updated, status=data.status)


@router.get("/{event_id}", response_model=EventResponse)
async def get_event(
    event_id: UUID, db: DBSession, current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    return await event_service.get_event(db, event_id, resolved)


@router.put("/{event_id}/handle", response_model=EventResponse)
async def handle_event(
    event_id: UUID, data: EventHandleRequest, db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    return await event_service.handle_event(
        db, event_id, resolved, data.status, current_user,
    )
