from uuid import UUID

from fastapi import APIRouter, Body, Depends, File, Query, UploadFile

from app.core.dependencies import DBSession, RedisClient, require_role
from app.core.exceptions import BadRequestException
from app.models.user import User
from app.schemas.audit_log_schema import AuditLogListResponse, AuditLogResponse
from app.schemas.enterprise_governance_schema import (
    QuotaDashboardResponse,
    UsageDailyRow,
    UsageMeteringResponse,
    UsageQuotasUpdate,
)
from app.schemas.user_schema import PlatformUserListResponse, PlatformUserResponse
from app.schemas.vision_schema import (
    AIModelCreate,
    AIModelResponse,
    AIModelRollbackRequest,
    AIModelSuperadminListItem,
    AIModelUpdate,
    AIModelUploadWeightResponse,
    AIModelVersionsResponse,
    CompanyCloneRequest,
    CompanyCreate,
    CompanyResponse,
    CompanyUpdate,
    CompanyUsageStatsResponse,
)
from app.services import (
    observability_service,
    superadmin_service,
    usage_metering_service,
    user_service,
)
from app.services.feature_flags import FeatureFlag, feature_flags
from app.services.platform_model_health import (
    PlatformModelHealthSummary,
    check_platform_models_health,
)
from app.utils.upload_validation import read_capped

router = APIRouter(prefix="/superadmin", tags=["Superadmin"])


# ── Company Management ──


@router.get("/companies", response_model=list[CompanyResponse])
async def list_companies(
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=1000),
    is_active: bool | None = Query(default=None),
):
    companies, _ = await superadmin_service.list_companies(db, skip, limit, is_active)
    return companies


@router.post("/companies", response_model=CompanyResponse, status_code=201)
async def create_company(
    data: CompanyCreate,
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
):
    return await superadmin_service.create_company(db, data)


@router.get("/companies/{company_id}", response_model=CompanyResponse)
async def get_company(
    company_id: UUID,
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
):
    return await superadmin_service.get_company(db, company_id)


@router.get("/companies/{company_id}/usage", response_model=CompanyUsageStatsResponse)
async def get_company_usage(
    company_id: UUID,
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
):
    """Cameras, pipelines (via cameras), and event volume in the last 30 days."""
    return await superadmin_service.get_company_usage_stats(db, company_id)


@router.get(
    "/companies/{company_id}/metering",
    response_model=UsageMeteringResponse,
)
async def get_company_metering(
    company_id: UUID,
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
    limit: int = Query(default=31, ge=1, le=90),
):
    """Daily rollups + month totals vs soft/hard usage quotas."""
    await superadmin_service.get_company(db, company_id)
    verdict = await usage_metering_service.check_usage_quotas(db, company_id)
    daily_rows = await usage_metering_service.list_daily_usage(
        db, company_id, limit=limit
    )
    return UsageMeteringResponse(
        company_id=company_id,
        plan_tier=verdict.plan_tier,
        period_start=str(verdict.usage.get("period_start")),
        period_end=str(verdict.usage.get("period_end")),
        month_totals={
            k: float(verdict.usage[k])
            for k in ("camera_hours_month", "events_month", "inference_month")
            if k in verdict.usage
        },
        soft_limits=verdict.soft_limits,
        hard_limits=verdict.hard_limits,
        soft_exceeded=verdict.soft_exceeded,
        hard_exceeded=verdict.hard_exceeded,
        allowed=verdict.allowed,
        daily=[
            UsageDailyRow(
                usage_date=r.usage_date.isoformat(),
                camera_hours=float(r.camera_hours or 0),
                inference_count=int(r.inference_count or 0),
                event_count=int(r.event_count or 0),
            )
            for r in daily_rows
        ],
    )


@router.get(
    "/companies/{company_id}/quota-dashboard",
    response_model=QuotaDashboardResponse,
)
async def get_company_quota_dashboard(
    company_id: UUID,
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
):
    await superadmin_service.get_company(db, company_id)
    return await usage_metering_service.build_quota_dashboard(db, company_id)


@router.put("/companies/{company_id}/usage-quotas", response_model=CompanyResponse)
async def set_company_usage_quotas(
    company_id: UUID,
    data: UsageQuotasUpdate,
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
):
    """Set soft/hard monthly usage quotas (camera-hours, events, inference)."""
    payload = data.model_dump(exclude_none=True)
    company = await usage_metering_service.set_usage_quotas(db, company_id, payload)
    return company


@router.put("/companies/{company_id}", response_model=CompanyResponse)
async def update_company(
    company_id: UUID,
    data: CompanyUpdate,
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
):
    return await superadmin_service.update_company(db, company_id, data)


@router.post("/companies/{company_id}/clone-from-template")
async def clone_company_from_template(
    company_id: UUID,
    data: CompanyCloneRequest,
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
):
    """Clone all pipelines and configurations from a template company."""
    cloned_count = await superadmin_service.clone_pipelines_from_template(
        db, company_id, data.template_company_id
    )
    return {
        "message": f"Successfully cloned {cloned_count} pipelines",
        "cloned_count": cloned_count,
    }


# ── Platform-wide users ──


@router.get("/users", response_model=PlatformUserListResponse)
async def list_platform_users(
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
    company_id: UUID | None = Query(default=None),
    role: str | None = Query(
        default=None,
        description="Filter by effective RBAC role code (system or custom); falls back to legacy users.role when unassigned",
    ),
    q: str | None = Query(default=None, max_length=200),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
):
    """List every user in the database with optional filters (tenant + search)."""
    rows, total = await user_service.list_users_platform(
        db,
        skip=skip,
        limit=limit,
        company_id=company_id,
        role=role,
        q=q,
    )
    users = [u for u, _ in rows]
    enriched = await user_service.enrich_user_responses(db, users)
    enriched_by_id = {item.id: item for item in enriched}
    items = [
        PlatformUserResponse.model_validate(
            {
                **enriched_by_id[u.id].model_dump(),
                "company_name": cname,
            }
        )
        for u, cname in rows
    ]
    return PlatformUserListResponse(items=items, total=total)


@router.get("/observability")
async def get_platform_observability(
    redis_client: RedisClient,
    _: User = Depends(require_role("superadmin")),
):
    """Redis task queue depth and worker heartbeat keys (SRS ops dashboard)."""
    return await observability_service.get_redis_observability(redis_client)


# ── Global AI Model Management ──


@router.post("/models", response_model=list[AIModelResponse], status_code=201)
async def create_global_ai_model(
    data: AIModelCreate,
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
):
    return await superadmin_service.create_global_ai_model(db, data)


@router.get("/models", response_model=list[AIModelSuperadminListItem])
async def list_all_ai_models(
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
):
    return await superadmin_service.list_all_ai_models(db, skip, limit)


@router.get("/platform-models/health", response_model=PlatformModelHealthSummary)
async def get_platform_models_health(
    _: User = Depends(require_role("superadmin")),
):
    return check_platform_models_health()


@router.put("/models/{model_id}", response_model=AIModelResponse)
async def update_global_ai_model(
    model_id: UUID,
    data: AIModelUpdate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin")),
):
    return await superadmin_service.update_global_ai_model(
        db, model_id, data, user_id=current_user.id
    )


@router.post("/models/{model_id}/rollback", response_model=AIModelResponse)
async def rollback_global_ai_model(
    model_id: UUID,
    body: AIModelRollbackRequest,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_role("superadmin")),
):
    """Rollback น้ำหนัก AI model ไปยัง version ก่อนหน้า (ระดับ superadmin)"""
    from sqlalchemy import select

    from app.models.vision import Pipeline
    from app.services.ai_model_versioning import rollback_to_version
    from app.services.redis_service import RedisService

    model = await superadmin_service.get_global_ai_model(db, model_id)

    ok = rollback_to_version(
        model,
        body.target_file_path,
        changed_by_user_id=current_user.id,
    )
    if not ok:
        raise BadRequestException(
            detail="Target file path not found in version history"
        )

    await db.flush()
    await db.refresh(model)

    if body.restart_pipelines:
        pipe_stmt = select(Pipeline).where(
            Pipeline.model_id == model_id,
            Pipeline.status == "running",
        )
        pipe_result = await db.execute(pipe_stmt)
        running_pipes = list(pipe_result.scalars().all())
        if running_pipes:
            svc = RedisService(redis)
            for pipe in running_pipes:
                await svc.enqueue_task({"action": "stop", "pipeline_id": str(pipe.id)})
            for pipe in running_pipes:
                await svc.enqueue_task({"action": "start", "pipeline_id": str(pipe.id)})

    return model


@router.get("/models/{model_id}/versions", response_model=AIModelVersionsResponse)
async def get_global_ai_model_versions(
    model_id: UUID,
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
):
    """น้ำหนักปัจจุบัน + `previous_file_paths` สำหรับเปิดใช้ path เดิม (rollback) ใน UI."""
    return await superadmin_service.get_global_ai_model_versions(db, model_id)


_MAX_WEIGHT_UPLOAD_BYTES = 512 * 1024 * 1024


@router.post("/models/upload-weight", response_model=AIModelUploadWeightResponse)
async def upload_global_model_weight(
    file: UploadFile = File(...),
    _: User = Depends(require_role("superadmin")),
):
    """อัปโหลดน้ำหนักไปที่ ``MODELS_STORE_DIR`` (ค่าเริ่ม `/app/models_store`) ชื่อไฟล์มี UUID — ไม่ทับของเดิม."""
    raw = await read_capped(file, _MAX_WEIGHT_UPLOAD_BYTES, "Model weight")
    return await superadmin_service.upload_global_model_weight(raw, file.filename)


# ── Feature Flags ──


@router.get("/feature-flags")
async def get_feature_flags(
    _: User = Depends(require_role("superadmin")),
):
    return feature_flags.all_flags()


@router.put("/feature-flags/{flag_name}")
async def set_feature_flag(
    flag_name: str,
    enabled: bool = Body(..., embed=True),
    _: User = Depends(require_role("superadmin")),
):
    try:
        flag = FeatureFlag(flag_name)
    except ValueError as exc:
        from app.core.exceptions import BadRequestException

        raise BadRequestException(detail=f"Unknown feature flag: {flag_name}") from exc
    feature_flags.set_flag(flag, enabled)
    return {"flag": flag_name, "enabled": enabled}


# ── Audit Logs ──


@router.get("/audit-logs", response_model=AuditLogListResponse)
async def list_audit_logs(
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
    company_id: UUID | None = Query(default=None),
    user_id: UUID | None = Query(default=None),
    action: str | None = Query(default=None),
    resource_type: str | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
):
    from app.services import audit_service

    logs, total = await audit_service.list_audit_logs(
        db,
        company_id=company_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        skip=skip,
        limit=limit,
    )
    return AuditLogListResponse(
        items=[AuditLogResponse.model_validate(r) for r in logs],
        total=total,
    )


@router.get("/audit-logs/export")
async def export_audit_logs(
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
    fmt: str = Query(default="csv", pattern="^(csv|json)$"),
    company_id: UUID | None = Query(default=None),
    user_id: UUID | None = Query(default=None),
    action: str | None = Query(default=None),
    resource_type: str | None = Query(default=None),
    limit: int = Query(default=10000, ge=1, le=100000),
):
    """Export audit logs (CSV or JSON) for compliance reporting."""
    import csv
    import io

    from fastapi.responses import JSONResponse, StreamingResponse

    from app.services import audit_service

    logs, _total = await audit_service.list_audit_logs(
        db,
        company_id=company_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        skip=0,
        limit=limit,
    )

    if fmt == "json":
        return JSONResponse(
            content=[
                AuditLogResponse.model_validate(r).model_dump(mode="json") for r in logs
            ]
        )

    columns = [
        "created_at",
        "action",
        "resource_type",
        "resource_id",
        "user_id",
        "company_id",
        "ip_address",
        "request_id",
    ]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(columns)
    for r in logs:
        writer.writerow(
            [
                getattr(r, c, "") if getattr(r, c, None) is not None else ""
                for c in columns
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=audit-logs.csv"},
    )
