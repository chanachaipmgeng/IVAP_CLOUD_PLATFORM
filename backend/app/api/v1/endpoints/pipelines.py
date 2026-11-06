from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from app.core.dependencies import (
    CurrentUser,
    DBSession,
    RedisClient,
    require_permission,
)
from app.core.dependencies import resolve_tenant_company_id_strict as _resolve
from app.models.user import User
from app.schemas.vision_schema import (
    PipelineBulkActionResponse,
    PipelineBulkIdsRequest,
    PipelineCreate,
    PipelineFromPresetCreate,
    PipelineHealthResponse,
    PipelineListResponse,
    PipelineListSummary,
    PipelinePresetResponse,
    PipelineResponse,
    PipelineRunLogResponse,
    PipelineUpdate,
)
from app.services import (
    audit_service,
    pipeline_preset_service,
    shadow_model_service,
    vision_service,
)
from app.services.redis_service import RedisService

router = APIRouter(prefix="/pipelines", tags=["Pipelines"])


@router.get("/presets", response_model=list[PipelinePresetResponse])
async def list_pipeline_presets():
    return pipeline_preset_service.get_all_presets()


@router.post("/from-preset", response_model=PipelineResponse, status_code=201)
async def create_pipeline_from_preset(
    request: Request,
    data: PipelineFromPresetCreate,
    db: DBSession,
    current_user: User = Depends(require_permission("pipelines:write")),
    company_id: UUID | None = None,
):
    cid = _resolve(current_user, company_id)
    pipeline = await pipeline_preset_service.create_pipeline_from_preset(
        db, data, cid, current_user
    )
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="pipeline.create_from_preset",
        resource_type="pipeline",
        resource_id=str(pipeline.id),
        after_state={"name": pipeline.name, "preset_code": data.preset_code},
    )
    return pipeline


@router.post("", response_model=PipelineResponse, status_code=201)
async def create_pipeline(
    request: Request,
    data: PipelineCreate,
    db: DBSession,
    current_user: User = Depends(require_permission("pipelines:write")),
):
    pipeline = await vision_service.create_pipeline(db, data, current_user)
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="pipeline.create",
        resource_type="pipeline",
        resource_id=str(pipeline.id),
        after_state={"name": pipeline.name},
    )
    return pipeline


@router.get("", response_model=PipelineListResponse)
async def list_pipelines(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = None,
    q: str | None = Query(default=None, description="Search by camera or model name"),
    skip: int = Query(default=0, ge=0, description="Offset"),
    limit: int | None = Query(
        default=None, ge=1, le=500, description="Page size (none = all)"
    ),
    status: str | None = Query(
        default=None,
        description="Filter: running | stopped | error",
    ),
    camera_id: UUID | None = Query(
        default=None,
        description="Filter pipelines bound to this camera",
    ),
    location_id: UUID | None = Query(
        default=None,
        description="Filter by camera location",
    ),
    has_roi: bool | None = Query(
        default=None,
        description="True = ROI configured; false = no ROI",
    ),
    has_schedule: bool | None = Query(
        default=None,
        description="True = schedule enabled in ai_config",
    ),
    sort_by: str | None = Query(
        default=None,
        description="created_at | camera_name | status | model_name | stream_url",
    ),
    sort_dir: str | None = Query(default=None, description="asc | desc"),
):
    """รายการ pipeline พร้อม total count — ถ้าไม่ส่ง limit จะคืน records ทั้งหมด."""
    cid = _resolve(current_user, company_id)
    items, total = await vision_service.list_pipelines(
        db,
        cid,
        skip=skip,
        limit=limit,
        q=q,
        status=status,
        camera_id=camera_id,
        location_id=location_id,
        has_roi=has_roi,
        has_schedule=has_schedule,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
    summary = await vision_service.pipeline_list_status_summary(
        db,
        cid,
        q=q,
        camera_id=camera_id,
        location_id=location_id,
        has_roi=has_roi,
        has_schedule=has_schedule,
    )
    return PipelineListResponse(
        items=items,
        total=total,
        summary=PipelineListSummary(**summary),
    )


@router.get("/{pipeline_id}/health", response_model=PipelineHealthResponse)
async def get_pipeline_health(
    pipeline_id: UUID,
    db: DBSession,
    redis_client: RedisClient,
    current_user: CurrentUser,
    company_id: UUID | None = None,
):
    p = await vision_service.get_pipeline(
        db,
        pipeline_id,
        _resolve(current_user, company_id),
    )
    key = f"ai_vision:pipeline_heartbeat:{pipeline_id}"
    raw = await redis_client.get(key)
    worker_hb = raw is not None
    st = p.status
    # ``starting``/``running`` need a live heartbeat; ``stopping`` is not ready for live.
    active = st in ("running", "starting")
    healthy = (not active) or worker_hb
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

    from app.models.vision import Camera, Pipeline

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
    for pid, raw_val in zip(found_pids, redis_raw_values, strict=False):
        st = p_status_map[pid]
        worker_hb = raw_val is not None
        active = st in ("running", "starting")
        healthy = (not active) or worker_hb
        results.append(
            PipelineHealthResponse(
                pipeline_id=pid,
                db_status=st,
                worker_heartbeat=worker_hb,
                healthy=healthy,
            )
        )
    return results


@router.post("/bulk-start", response_model=PipelineBulkActionResponse)
async def bulk_start_pipelines(
    data: PipelineBulkIdsRequest,
    db: DBSession,
    redis_client: RedisClient,
    current_user: User = Depends(require_permission("pipelines:write")),
    company_id: UUID | None = None,
):
    """Start up to 100 pipelines; per-id failures do not abort the batch."""
    cid = _resolve(current_user, company_id)
    redis_svc = RedisService(redis_client)
    ok, failed, errors = await vision_service.bulk_start_pipelines(
        db,
        data.pipeline_ids,
        cid,
        redis_svc,
        user=current_user,
    )
    return PipelineBulkActionResponse(ok=ok, failed=failed, errors=errors)


@router.post("/bulk-stop", response_model=PipelineBulkActionResponse)
async def bulk_stop_pipelines(
    data: PipelineBulkIdsRequest,
    db: DBSession,
    redis_client: RedisClient,
    current_user: User = Depends(require_permission("pipelines:write")),
    company_id: UUID | None = None,
):
    """Stop up to 100 pipelines; per-id failures do not abort the batch."""
    cid = _resolve(current_user, company_id)
    redis_svc = RedisService(redis_client)
    ok, failed, errors = await vision_service.bulk_stop_pipelines(
        db,
        data.pipeline_ids,
        cid,
        redis_svc,
        user=current_user,
    )
    return PipelineBulkActionResponse(ok=ok, failed=failed, errors=errors)


@router.post("/bulk-delete", response_model=PipelineBulkActionResponse)
async def bulk_delete_pipelines(
    data: PipelineBulkIdsRequest,
    db: DBSession,
    redis_client: RedisClient,
    current_user: User = Depends(require_permission("pipelines:write")),
    company_id: UUID | None = None,
):
    """Delete up to 100 pipelines (running rows are stopped first)."""
    cid = _resolve(current_user, company_id)
    redis_svc = RedisService(redis_client)
    ok, failed, errors = await vision_service.bulk_delete_pipelines(
        db,
        data.pipeline_ids,
        cid,
        redis_svc,
    )
    return PipelineBulkActionResponse(ok=ok, failed=failed, errors=errors)


@router.get("/{pipeline_id}/run-log", response_model=list[PipelineRunLogResponse])
async def list_pipeline_run_log(
    pipeline_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = None,
    limit: int = Query(default=50, ge=1, le=200),
):
    """Recent start/stop/error audit rows for a pipeline."""
    cid = _resolve(current_user, company_id)
    return await vision_service.list_pipeline_run_log(
        db,
        pipeline_id,
        cid,
        limit=limit,
    )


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
    current_user: User = Depends(require_permission("pipelines:write")),
    company_id: UUID | None = None,
):
    redis_svc = RedisService(redis_client)
    return await vision_service.update_pipeline(
        db, pipeline_id, data, _resolve(current_user, company_id), redis_svc
    )


@router.post("/{pipeline_id}/start", response_model=PipelineResponse)
async def start_pipeline(
    request: Request,
    pipeline_id: UUID,
    db: DBSession,
    redis_client: RedisClient,
    current_user: User = Depends(require_permission("pipelines:write")),
    company_id: UUID | None = None,
):
    redis_svc = RedisService(redis_client)
    result = await vision_service.start_pipeline(
        db,
        pipeline_id,
        _resolve(current_user, company_id),
        redis_svc,
        user=current_user,
    )
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="pipeline.start",
        resource_type="pipeline",
        resource_id=str(pipeline_id),
    )
    return result


@router.post("/{pipeline_id}/stop", response_model=PipelineResponse)
async def stop_pipeline(
    request: Request,
    pipeline_id: UUID,
    db: DBSession,
    redis_client: RedisClient,
    current_user: User = Depends(require_permission("pipelines:write")),
    company_id: UUID | None = None,
):
    redis_svc = RedisService(redis_client)
    result = await vision_service.stop_pipeline(
        db,
        pipeline_id,
        _resolve(current_user, company_id),
        redis_svc,
        user=current_user,
    )
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="pipeline.stop",
        resource_type="pipeline",
        resource_id=str(pipeline_id),
    )
    return result


@router.post(
    "/{pipeline_id}/duplicate", response_model=PipelineResponse, status_code=201
)
async def duplicate_pipeline(
    pipeline_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("pipelines:write")),
    company_id: UUID | None = None,
):
    """Clone camera, model, and ai_config into a new stopped pipeline."""
    cid = _resolve(current_user, company_id)
    return await vision_service.duplicate_pipeline(db, pipeline_id, current_user, cid)


# ── Phase 4.4 — Shadow / A-B routes ────────────────────────────────────────


@router.get("/{pipeline_id}/shadow-summary")
async def shadow_summary(
    pipeline_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("pipelines:write")),
    company_id: UUID | None = None,
):
    """Aggregate primary-vs-shadow comparison metrics for the pipeline."""
    return await shadow_model_service.get_shadow_comparison_summary(
        db,
        pipeline_id=pipeline_id,
        company_id=_resolve(current_user, company_id),
    )


@router.post("/{pipeline_id}/promote-shadow", response_model=PipelineResponse)
async def promote_shadow(
    pipeline_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("pipelines:write")),
    company_id: UUID | None = None,
):
    """Promote the configured shadow model to be the new primary."""
    pipeline = await shadow_model_service.promote_shadow_model(
        db, pipeline_id=pipeline_id, company_id=_resolve(current_user, company_id)
    )
    return pipeline


@router.delete("/{pipeline_id}", status_code=204)
async def delete_pipeline(
    request: Request,
    pipeline_id: UUID,
    db: DBSession,
    redis_client: RedisClient,
    current_user: User = Depends(require_permission("pipelines:write")),
    company_id: UUID | None = None,
):
    """
    ลบ Pipeline ออกจากระบบ — ถ้า pipeline กำลัง running จะส่งคำสั่ง stop ให้ Worker
    ผ่าน Redis ก่อน จากนั้นจึงลบ record ออกจาก DB (cascade ลบ events ด้วย).
    """
    redis_svc = RedisService(redis_client)
    cid = _resolve(current_user, company_id)
    await vision_service.delete_pipeline(db, pipeline_id, cid, redis_svc)
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="pipeline.delete",
        resource_type="pipeline",
        resource_id=str(pipeline_id),
        company_id=cid,
    )
