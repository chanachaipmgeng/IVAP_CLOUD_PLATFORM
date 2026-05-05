"""Tenant-scoped AI model listing for pipelines and UI."""

from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile

from app.core.dependencies import DBSession, RedisClient, require_role, resolve_tenant_company_id_strict as _resolve_company_id
from app.core.exceptions import BadRequestException
from app.models.user import User
from app.schemas.vision_schema import (
    AIModelResponse,
    AIModelRollbackRequest,
    AIModelStatsResponse,
    AIModelUpdate,
    AIModelUploadWeightResponse,
    AIModelVersionsResponse,
)
from app.services import ai_model_stats_service, camera_service, superadmin_service

router = APIRouter(prefix="/ai-models", tags=["AI Models"])

_MAX_WEIGHT_UPLOAD_BYTES = 512 * 1024 * 1024


@router.get("", response_model=list[AIModelResponse])
async def list_company_ai_models(
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = Query(default=None, description="Required when caller is superadmin"),
):
    cid = _resolve_company_id(current_user, company_id)
    models = await camera_service.list_ai_models(db, cid)
    return models


@router.post("/upload-weight", response_model=AIModelUploadWeightResponse)
async def upload_company_model_weight(
    file: UploadFile = File(...),
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = Query(default=None, description="Required when caller is superadmin"),
):
    """อัปโหลดน้ำหนัก (ชื่อไฟล์ unique) — ใช้โฟลเดอร์เดียวกับ superadmin mount ``/app/models_store``."""
    _resolve_company_id(current_user, company_id)
    raw = await file.read()
    if len(raw) > _MAX_WEIGHT_UPLOAD_BYTES:
        raise BadRequestException(detail="File too large (max 512 MB)")
    return await superadmin_service.upload_global_model_weight(raw, file.filename)


@router.get("/{model_id}/stats", response_model=AIModelStatsResponse)
async def get_ai_model_stats(
    model_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = Query(default=None, description="Required when caller is superadmin"),
    days: int = Query(default=30, ge=1, le=365),
):
    cid = _resolve_company_id(current_user, company_id)
    return await ai_model_stats_service.get_ai_model_stats(db, cid, model_id, days=days)


@router.get("/{model_id}/versions", response_model=AIModelVersionsResponse)
async def get_company_ai_model_versions(
    model_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = Query(default=None, description="Required when caller is superadmin"),
):
    cid = _resolve_company_id(current_user, company_id)
    return await camera_service.get_ai_model_versions(db, model_id, cid)


@router.put("/{model_id}", response_model=AIModelResponse)
async def update_company_ai_model(
    model_id: UUID,
    data: AIModelUpdate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = Query(default=None, description="Required when caller is superadmin"),
):
    cid = _resolve_company_id(current_user, company_id)
    return await camera_service.update_ai_model(db, model_id, data, cid, user_id=current_user.id)


@router.post("/{model_id}/rollback", response_model=AIModelResponse)
async def rollback_company_ai_model(
    model_id: UUID,
    body: AIModelRollbackRequest,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = Query(default=None, description="Required when caller is superadmin"),
):
    """Rollback น้ำหนัก AI model ไปยัง version ก่อนหน้า.

    Optional: ``restart_pipelines=true`` เพื่อ stop → re-start pipeline ที่ใช้ model นี้อยู่.
    """
    from app.services.ai_model_versioning import rollback_to_version
    from app.services.redis_service import RedisService
    from app.models.vision import Pipeline
    from sqlalchemy import select

    cid = _resolve_company_id(current_user, company_id)
    model = await camera_service.get_ai_model(db, model_id, cid)

    ok = rollback_to_version(
        model,
        body.target_file_path,
        changed_by_user_id=current_user.id,
    )
    if not ok:
        raise BadRequestException(detail="Target file path not found in version history")

    await db.flush()
    await db.refresh(model)

    # Optionally restart running pipelines that use this model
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
