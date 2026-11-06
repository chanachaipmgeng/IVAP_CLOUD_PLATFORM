from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import CurrentUser, DBSession, require_permission
from app.core.dependencies import resolve_tenant_company_id as _resolve
from app.core.exceptions import BadRequestException
from app.models.user import User
from app.schemas.enterprise_governance_schema import NotificationDeliveryResponse
from app.schemas.event_feedback_schema import (
    FeedbackCreate,
    FeedbackResponse,
    SendEventToDatasetRequest,
    SendEventToDatasetResponse,
)
from app.schemas.event_schema import (
    BulkDeleteEventsRequest,
    BulkDeleteEventsResponse,
    BulkHandleRequest,
    BulkHandleResponse,
    EventCameraStats,
    EventCameraStatsResponse,
    EventHandleRequest,
    EventListResponse,
    EventResponse,
)
from app.services import (
    event_feedback_service,
    event_service,
    notification_delivery_service,
)

router = APIRouter(prefix="/events", tags=["Events"])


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
    q: str | None = Query(
        default=None, description="Keyword: matches event_type or payload (JSON) text"
    ),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
):
    resolved = _resolve(current_user, company_id)
    items, total, summary = await event_service.list_events(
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
    return EventListResponse(items=items, total=total, summary=summary)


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
    q: str | None = Query(
        default=None, description="Keyword: matches event_type or payload text"
    ),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
):
    """Face recognition events (both known and unknown faces)."""
    resolved = _resolve(current_user, company_id)
    items, total, summary = await event_service.list_events(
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
    return EventListResponse(items=items, total=total, summary=summary)


@router.get("/pending-count")
async def get_pending_count(db: DBSession, current_user: CurrentUser):
    resolved = _resolve(current_user)
    count = await event_service.count_pending_events(db, resolved)
    return {"count": count}


@router.get("/stats/by-camera", response_model=EventCameraStatsResponse)
async def get_event_stats_by_camera(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
    hours: int = Query(default=24, ge=1, le=168),
):
    """Per-camera event aggregation (severity buckets) — Command Center risk map."""
    resolved = _resolve(current_user, company_id)
    rows = await event_service.get_event_stats_by_camera(db, resolved, hours=hours)
    return EventCameraStatsResponse(
        items=[EventCameraStats(**row) for row in rows], hours=hours
    )


@router.post("/bulk-delete", response_model=BulkDeleteEventsResponse)
async def bulk_delete_events(
    data: BulkDeleteEventsRequest,
    db: DBSession,
    current_user: User = Depends(require_permission("events:write")),
    company_id: UUID | None = Query(default=None),
):
    """Delete events (and snapshot/clip files + playback rows for event clips)."""
    resolved = _resolve(current_user, company_id)
    deleted, media_removed = await event_service.bulk_delete_events(
        db,
        resolved,
        event_ids=data.event_ids,
        pipeline_id=data.pipeline_id,
        camera_id=data.camera_id,
        event_type=data.event_type,
        status=data.status,
        start_date=data.start_date,
        end_date=data.end_date,
        q=data.q,
        delete_media=data.delete_media,
    )
    return BulkDeleteEventsResponse(deleted=deleted, media_files_removed=media_removed)


@router.post("/bulk-handle", response_model=BulkHandleResponse)
async def bulk_handle_events(
    data: BulkHandleRequest,
    db: DBSession,
    current_user: User = Depends(require_permission("events:write")),
    company_id: UUID | None = Query(default=None),
):
    """Bulk update status ของ events หลายรายการพร้อมกัน (เฉพาะ pending events เท่านั้น)."""
    resolved = _resolve(current_user, company_id)
    updated = await event_service.bulk_handle_events(
        db,
        data.event_ids,
        data.status,
        resolved,
        current_user,
    )
    return BulkHandleResponse(updated=updated, status=data.status)


@router.get("/{event_id}", response_model=EventResponse)
async def get_event(
    event_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    return await event_service.get_event_response(db, event_id, resolved)


@router.get(
    "/{event_id}/notification-deliveries",
    response_model=list[NotificationDeliveryResponse],
)
async def list_event_notification_deliveries(
    event_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
):
    resolved = _resolve(current_user, company_id)
    await event_service.get_event(db, event_id, resolved)
    return await notification_delivery_service.list_deliveries_for_event(
        db, resolved, event_id, limit=limit
    )


@router.put("/{event_id}/handle", response_model=EventResponse)
async def handle_event(
    event_id: UUID,
    data: EventHandleRequest,
    db: DBSession,
    current_user: User = Depends(require_permission("events:write")),
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    return await event_service.handle_event(
        db,
        event_id,
        resolved,
        data.status,
        current_user,
    )


# ── Phase 1.3: Active Learning Loop ────────────────────────────────────────


@router.post("/{event_id}/feedback", response_model=FeedbackResponse, status_code=201)
async def submit_event_feedback(
    event_id: UUID,
    data: FeedbackCreate,
    db: DBSession,
    current_user: User = Depends(require_permission("events:read")),
    company_id: UUID | None = Query(default=None),
):
    """Submit reviewer verdict on an event — used for active-learning loop."""
    resolved = _resolve(current_user, company_id)
    try:
        row = await event_feedback_service.create_feedback(
            db,
            company_id=resolved,
            event_id=event_id,
            verdict=data.verdict,
            reviewer_user_id=current_user.id,
            corrected_labels=data.corrected_labels,
            notes=data.notes,
        )
    except ValueError as exc:
        raise BadRequestException(detail=str(exc)) from exc
    return FeedbackResponse.model_validate(row)


@router.get("/{event_id}/feedback", response_model=list[FeedbackResponse])
async def list_event_feedback(
    event_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    rows = await event_feedback_service.list_feedback_for_event(
        db, company_id=resolved, event_id=event_id
    )
    return [FeedbackResponse.model_validate(r) for r in rows]


@router.post(
    "/{event_id}/send-to-dataset",
    response_model=SendEventToDatasetResponse,
    status_code=201,
)
async def send_event_to_dataset_endpoint(
    event_id: UUID,
    body: SendEventToDatasetRequest,
    db: DBSession,
    current_user: User = Depends(require_permission("events:write")),
    company_id: UUID | None = Query(default=None),
):
    """Copy event snapshot + YOLO label into the chosen dataset (Phase 1.3)."""
    resolved = _resolve(current_user, company_id)
    try:
        img, written = await event_feedback_service.send_event_to_dataset(
            db,
            company_id=resolved,
            event_id=event_id,
            dataset_id=body.dataset_id,
            use_corrected_labels=body.use_corrected_labels,
        )
    except ValueError as exc:
        raise BadRequestException(detail=str(exc)) from exc
    return SendEventToDatasetResponse(
        dataset_image_id=img.id, annotations_written=written
    )
