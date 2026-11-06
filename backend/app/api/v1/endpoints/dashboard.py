"""Dashboard analytics endpoints — aggregated stats for the tenant dashboard and analytics."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Query

from app.core.dependencies import CurrentUser, DBSession, RedisClient
from app.core.dependencies import resolve_tenant_company_id as _resolve
from app.services import camera_health_service as camera_health_svc
from app.services import dashboard_service as dash_svc
from app.services import spatial_analytics_service as spatial_svc

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/aggregates")
async def get_dashboard_aggregates(
    db: DBSession,
    redis: RedisClient,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
    days: int | None = Query(
        default=None,
        ge=1,
        le=365,
        description="ช่วงวันล่างสุดของ events-by-day เมื่อไม่ส่ง start_date (ค่าเริ่มฝั่ง service = 7)",
    ),
    type_days: int | None = Query(
        default=None,
        ge=1,
        le=365,
        description="ช่วงวันสำหรับ events-by-type; ถ้าไม่ส่งจะใช้ค่า days หรือค่าเริ่ม 30",
    ),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    pipeline_id: UUID | None = Query(default=None),
    camera_id: UUID | None = Query(default=None),
    heatmap_timezone: str | None = Query(
        default=None,
        max_length=80,
        description="IANA เช่น Asia/Bangkok — ใช้กับ events_by_dow_hour (ค่าเริ่ม UTC)",
    ),
):
    """รวม summary + events_by_day + events_by_type + events_by_status ในคำขอเดียว (แคช Redis สั้น)."""
    return await dash_svc.get_dashboard_aggregates(
        db,
        redis,
        user=current_user,
        company_id=company_id,
        days=days,
        type_days=type_days,
        start_date=start_date,
        end_date=end_date,
        pipeline_id=pipeline_id,
        camera_id=camera_id,
        heatmap_timezone=heatmap_timezone,
    )


@router.get(
    "/summary",
    deprecated=True,
    summary="[Deprecated] ใช้ GET /dashboard/aggregates แทน — endpoint นี้จะถูกลบในรุ่นถัดไป",
)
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
    return await dash_svc.get_summary_payload(
        db,
        cid,
        start_date,
        end_date,
        pipeline_id,
        camera_id,
    )


@router.get(
    "/events-by-day",
    deprecated=True,
    summary="[Deprecated] ใช้ GET /dashboard/aggregates แทน",
)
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
    return await dash_svc.get_events_by_day_payload(
        db,
        cid,
        days=days,
        start_date=start_date,
        end_date=end_date,
        pipeline_id=pipeline_id,
        camera_id=camera_id,
    )


@router.get(
    "/events-by-type",
    deprecated=True,
    summary="[Deprecated] ใช้ GET /dashboard/aggregates แทน",
)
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
    return await dash_svc.get_events_by_type_payload(
        db,
        cid,
        type_days=days,
        start_date=start_date,
        end_date=end_date,
        pipeline_id=pipeline_id,
        camera_id=camera_id,
    )


@router.get(
    "/events-by-status",
    deprecated=True,
    summary="[Deprecated] ใช้ GET /dashboard/aggregates แทน",
)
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
    return await dash_svc.get_events_by_status_payload(
        db,
        cid,
        start_date,
        end_date,
        pipeline_id,
        camera_id,
    )


@router.get("/spatial-heatmap")
async def get_spatial_heatmap(
    db: DBSession,
    redis: RedisClient,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    pipeline_id: UUID | None = Query(default=None),
    camera_id: UUID | None = Query(default=None),
    grid_size: int = Query(default=20, ge=5, le=50, description="Grid resolution NxN"),
):
    """Spatial heatmap from detection bounding box centroids (grid NxN)."""
    cid = _resolve(current_user, company_id)
    return await spatial_svc.get_spatial_heatmap_payload(
        db,
        cid,
        start_date=start_date,
        end_date=end_date,
        pipeline_id=pipeline_id,
        camera_id=camera_id,
        grid_size=grid_size,
        redis=redis,
    )


@router.get("/dwell-time")
async def get_dwell_time(
    db: DBSession,
    redis: RedisClient,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    pipeline_id: UUID | None = Query(default=None),
    camera_id: UUID | None = Query(default=None),
):
    """Dwell time estimation per camera based on event session clustering."""
    cid = _resolve(current_user, company_id)
    return await spatial_svc.get_dwell_time_payload(
        db,
        cid,
        start_date=start_date,
        end_date=end_date,
        pipeline_id=pipeline_id,
        camera_id=camera_id,
        redis=redis,
    )


@router.get("/camera-health")
async def get_camera_health(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
    hours: int = Query(default=24, ge=1, le=24 * 30),
):
    """Phase 4.6 — per-camera quality heatmap (FPS, blur, brightness, …)."""
    cid = _resolve(current_user, company_id)
    return await camera_health_svc.get_camera_health_heatmap(
        db, company_id=cid, hours=hours
    )
