"""Tenant-scoped AI model listing for pipelines and UI."""

from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile

from app.core.dependencies import DBSession, require_role
from app.core.exceptions import BadRequestException
from app.models.user import User, UserRole
from app.schemas.vision_schema import (
    AIModelResponse,
    AIModelStatsResponse,
    AIModelUpdate,
    AIModelUploadWeightResponse,
    AIModelVersionsResponse,
)
from app.services import ai_model_stats_service, camera_service, superadmin_service

router = APIRouter(prefix="/ai-models", tags=["AI Models"])

_MAX_WEIGHT_UPLOAD_BYTES = 512 * 1024 * 1024


def _resolve_company_id(user: User, company_id: UUID | None) -> UUID:
    if user.role == UserRole.SUPERADMIN:
        if company_id is None:
            raise BadRequestException(detail="company_id is required for superadmin")
        return company_id
    if user.company_id is None:
        raise BadRequestException(detail="User has no company assigned")
    return user.company_id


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
    return await camera_service.update_ai_model(db, model_id, data, cid)
