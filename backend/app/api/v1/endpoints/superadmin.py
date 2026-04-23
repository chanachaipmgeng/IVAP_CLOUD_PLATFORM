from uuid import UUID

from fastapi import APIRouter, Body, Depends, File, Query, UploadFile

from app.core.dependencies import DBSession, RedisClient, require_role
from app.models.user import User
from app.schemas.audit_log_schema import AuditLogListResponse, AuditLogResponse
from app.schemas.user_schema import PlatformUserListResponse, PlatformUserResponse, UserResponse
from app.core.exceptions import BadRequestException
from app.schemas.vision_schema import (
    AIModelCreate,
    AIModelResponse,
    AIModelUpdate,
    AIModelUploadWeightResponse,
    AIModelVersionsResponse,
    CompanyCreate,
    CompanyResponse,
    CompanyUpdate,
    CompanyUsageStatsResponse,
)
from app.services import observability_service, superadmin_service, user_service
from app.services.feature_flags import FeatureFlag, feature_flags

router = APIRouter(prefix="/superadmin", tags=["Superadmin"])


# ── Company Management ──

@router.get("/companies", response_model=list[CompanyResponse])
async def list_companies(
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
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


@router.put("/companies/{company_id}", response_model=CompanyResponse)
async def update_company(
    company_id: UUID,
    data: CompanyUpdate,
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
):
    return await superadmin_service.update_company(db, company_id, data)


# ── Platform-wide users ──


@router.get("/users", response_model=PlatformUserListResponse)
async def list_platform_users(
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
    company_id: UUID | None = Query(default=None),
    role: str | None = Query(default=None),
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
    items = [
        PlatformUserResponse.model_validate(
            {**UserResponse.from_user(u).model_dump(), "company_name": cname}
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


@router.get("/models", response_model=list[AIModelResponse])
async def list_all_ai_models(
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
):
    return await superadmin_service.list_all_ai_models(db, skip, limit)


@router.put("/models/{model_id}", response_model=AIModelResponse)
async def update_global_ai_model(
    model_id: UUID,
    data: AIModelUpdate,
    db: DBSession,
    _: User = Depends(require_role("superadmin")),
):
    return await superadmin_service.update_global_ai_model(db, model_id, data)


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
    raw = await file.read()
    if len(raw) > _MAX_WEIGHT_UPLOAD_BYTES:
        raise BadRequestException(detail="File too large (max 512 MB)")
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
    except ValueError:
        from app.core.exceptions import BadRequestException
        raise BadRequestException(detail=f"Unknown feature flag: {flag_name}")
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
        db, company_id=company_id, user_id=user_id,
        action=action, resource_type=resource_type,
        skip=skip, limit=limit,
    )
    return AuditLogListResponse(
        items=[AuditLogResponse.model_validate(r) for r in logs],
        total=total,
    )
