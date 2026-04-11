from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import CurrentUser, DBSession, require_role
from app.models.user import User, UserRole
from app.schemas.event_schema import EventListResponse, EventResponse
from app.services import event_service

router = APIRouter(prefix="/events", tags=["Events"])


def _resolve(user: User, company_id: UUID | None = None) -> UUID:
    if user.role == UserRole.SUPERADMIN:
        return company_id  # type: ignore[return-value]
    return user.company_id  # type: ignore[return-value]


@router.get("", response_model=EventListResponse)
async def list_events(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
    pipeline_id: UUID | None = Query(default=None),
    event_type: str | None = Query(default=None),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
):
    resolved = _resolve(current_user, company_id)
    events, total = await event_service.list_events(
        db,
        company_id=resolved,
        pipeline_id=pipeline_id,
        event_type=event_type,
        start_date=start_date,
        end_date=end_date,
        skip=skip,
        limit=limit,
    )
    return EventListResponse(items=events, total=total)


@router.get("/{event_id}", response_model=EventResponse)
async def get_event(
    event_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    return await event_service.get_event(db, event_id, resolved)
