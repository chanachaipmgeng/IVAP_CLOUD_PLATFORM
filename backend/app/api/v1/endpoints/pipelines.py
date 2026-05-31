from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import CurrentUser, DBSession, RedisClient, require_role, resolve_tenant_company_id_strict as _resolve
from app.models.user import User
from app.schemas.vision_schema import (
    PipelineCreate,
    PipelineHealthResponse,
    PipelineListResponse,
    PipelineResponse,
    PipelineUpdate,
)

from app.services import shadow_model_service, vision_service
from app.services.redis_service import RedisService

router = APIRouter(prefix="/pipelines", tags=["Pipelines"])


@router.post("", response_model=PipelineResponse, status_code=201)
async def create_pipeline(
    data: PipelineCreate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
):
    return await vision_service.create_pipeline(db, data, current_user)


@router.get("", response_model=PipelineListResponse)
async def list_pipelines(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = None,
    q: str | None = Query(default=None, description="Search by camera or model name"),
    skip: int = Query(default=0, ge=0, description="Offset"),
    limit: int | None = Query(default=None, ge=1, le=500, description="Page size (none = all)"),
    status: str | None = Query(
        default=None,
        description="Filter: running | stopped | error",
    ),
    camera_id: UUID | None = Query(
        default=None,
        description="Filter pipelines bound to this camera",
    ),
    sort_by: str | None = Query(
        default=None,
        description="created_at | camera_name | status | model_name | stream_url",
    ),
    sort_dir: str | None = Query(default=None, description="asc | desc"),
):
    """รายการ pipeline พร้อม total count — ถ้าไม่ส่ง limit จะคืน records ทั้งหมด."""
    items, total = await vision_service.list_pipelines(
        db,
        _resolve(current_user, company_id),
        skip=skip,
        limit=limit,
        q=q,
        status=status,
        camera_id=camera_id,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
    return PipelineListResponse(items=items, total=total)



@router.get("/{pipeline_id}/health", response_model=PipelineHealthResponse)
async def get_pipeline_health(
    pipeline_id: UUID,
    db: DBSession,
    redis_client: RedisClient,
    current_user: CurrentUser,
    company_id: UUID | None = None,
):
    p = await vision_service.get_pipeline(
        db, pipeline_id, _resolve(current_user, company_id),
    )
    key = f"ai_vision:pipeline_heartbeat:{pipeline_id}"
    raw = await redis_client.get(key)
    worker_hb = raw is not None
    st = p.status
    healthy = st != "running" or worker_hb
    return PipelineHealthResponse(
        pipeline_id=pipeline_id,
        db_status=st,
        worker_heartbeat=worker_hb,
        healthy=healthy,
    )


@router.get("/health/batch", response_model=list[PipelineHealthResponse])
async def get_pipelines_health_batch(
    db: DBSession,
    redis_client: RedisClient,
    current_user: CurrentUser,
    ids: str = Query(
        ...,
        description="Comma-separated pipeline UUIDs (max 100)",
    ),
    company_id: UUID | None = None,
):
    """Batch health check — resolves N+1 by fetching multiple pipeline
    heartbeats in a single request.  ``ids`` is a comma-separated list of
    pipeline UUIDs (max 100).
    """
    raw_ids = [s.strip() for s in ids.split(",") if s.strip()]
    if len(raw_ids) > 100:
        from app.core.exceptions import BadRequestException
        raise BadRequestException(detail="Maximum 100 pipeline IDs per batch")
    cid = _resolve(current_user, company_id)
    
    valid_pids = []
    for raw_id in raw_ids:
        try:
            valid_pids.append(UUID(raw_id))
        except ValueError:
            continue

    if not valid_pids:
        return []

    from sqlalchemy import select
    from app.models.vision import Pipeline, Camera
    
    stmt = (
        select(Pipeline.id, Pipeline.status)
        .join(Camera, Pipeline.camera_id == Camera.id)
        .where(Pipeline.id.in_(valid_pids))
        .where(Camera.company_id == cid)
    )
    db_rows = (await db.execute(stmt)).all()
    
    p_status_map = {row.id: row.status for row in db_rows}
    found_pids = list(p_status_map.keys())
    
    if not found_pids:
        return []

    redis_keys = [f"ai_vision:pipeline_heartbeat:{pid}" for pid in found_pids]
    redis_raw_values = await redis_client.mget(redis_keys)
    
    results: list[PipelineHealthResponse] = []
    for pid, raw_val in zip(found_pids, redis_raw_values):
        st = p_status_map[pid]
        worker_hb = raw_val is not None
        healthy = st != "running" or worker_hb
        results.append(PipelineHealthResponse(
            pipeline_id=pid,
            db_status=st,
            worker_heartbeat=worker_hb,
            healthy=healthy,
        ))
    return results


@router.get("/{pipeline_id}", response_model=PipelineResponse)
async def get_pipeline(
    pipeline_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = None,
):
    return await vision_service.get_pipeline(
        db, pipeline_id, _resolve(current_user, company_id)
    )


@router.put("/{pipeline_id}", response_model=PipelineResponse)
async def update_pipeline(
    pipeline_id: UUID,
    data: PipelineUpdate,
    db: DBSession,
    redis_client: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    redis_svc = RedisService(redis_client)
    return await vision_service.update_pipeline(
        db, pipeline_id, data, _resolve(current_user, company_id), redis_svc
    )


@router.post("/{pipeline_id}/start", response_model=PipelineResponse)
async def start_pipeline(
    pipeline_id: UUID,
    db: DBSession,
    redis_client: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    redis_svc = RedisService(redis_client)
    return await vision_service.start_pipeline(
        db, pipeline_id, _resolve(current_user, company_id), redis_svc
    )


@router.post("/{pipeline_id}/stop", response_model=PipelineResponse)
async def stop_pipeline(
    pipeline_id: UUID,
    db: DBSession,
    redis_client: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    redis_svc = RedisService(redis_client)
    return await vision_service.stop_pipeline(
        db, pipeline_id, _resolve(current_user, company_id), redis_svc
    )


# ── Phase 4.4 — Shadow / A-B routes ────────────────────────────────────────


@router.get("/{pipeline_id}/shadow-summary")
async def shadow_summary(
    pipeline_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
):
    """Aggregate primary-vs-shadow comparison metrics for the pipeline."""
    return await shadow_model_service.get_shadow_comparison_summary(
        db, pipeline_id=pipeline_id
    )


@router.post("/{pipeline_id}/promote-shadow", response_model=PipelineResponse)
async def promote_shadow(
    pipeline_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    """Promote the configured shadow model to be the new primary."""
    pipeline = await shadow_model_service.promote_shadow_model(
        db, pipeline_id=pipeline_id, company_id=_resolve(current_user, company_id)
    )
    return pipeline


@router.delete("/{pipeline_id}", status_code=204)
async def delete_pipeline(
    pipeline_id: UUID,
    db: DBSession,
    redis_client: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    """
    ลบ Pipeline ออกจากระบบ — ถ้า pipeline กำลัง running จะส่งคำสั่ง stop ให้ Worker
    ผ่าน Redis ก่อน จากนั้นจึงลบ record ออกจาก DB (cascade ลบ events ด้วย).
    """
    redis_svc = RedisService(redis_client)
    await vision_service.delete_pipeline(
        db, pipeline_id, _resolve(current_user, company_id), redis_svc
    )

