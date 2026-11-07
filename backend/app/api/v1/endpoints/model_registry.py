"""Model registry API — list/get/register/activate over ``ai_model_versions``."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import DBSession, require_permission
from app.core.dependencies import (
    resolve_tenant_company_id_strict as _resolve_company_id,
)
from app.models.user import User
from app.schemas.model_registry_schema import (
    ModelRegistryEntry,
    ModelRegistryListResponse,
    ModelRegistryRegisterRequest,
)
from app.services import model_registry_service

router = APIRouter(prefix="/model-registry", tags=["Model Registry"])


@router.get("", response_model=ModelRegistryListResponse)
async def list_model_registry(
    db: DBSession,
    current_user: User = Depends(require_permission("models:read")),
    company_id: UUID | None = Query(
        default=None, description="Required when caller is superadmin"
    ),
    current_only: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    cid = _resolve_company_id(current_user, company_id)
    return await model_registry_service.list_registry(
        db, cid, current_only=current_only, limit=limit, offset=offset
    )


@router.get("/{version_id}", response_model=ModelRegistryEntry)
async def get_model_registry_entry(
    version_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("models:read")),
    company_id: UUID | None = Query(
        default=None, description="Required when caller is superadmin"
    ),
):
    cid = _resolve_company_id(current_user, company_id)
    return await model_registry_service.get_registry_entry(db, cid, version_id)


@router.post("", response_model=ModelRegistryEntry, status_code=201)
async def register_model_weight(
    body: ModelRegistryRegisterRequest,
    db: DBSession,
    current_user: User = Depends(require_permission("models:write")),
    company_id: UUID | None = Query(
        default=None, description="Required when caller is superadmin"
    ),
):
    cid = _resolve_company_id(current_user, company_id)
    return await model_registry_service.register_weight(
        db,
        cid,
        body,
        created_by_user_id=current_user.id,
        actor=current_user,
    )


@router.post("/{version_id}/activate", response_model=ModelRegistryEntry)
async def activate_model_version(
    version_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("models:write")),
    company_id: UUID | None = Query(
        default=None, description="Required when caller is superadmin"
    ),
):
    cid = _resolve_company_id(current_user, company_id)
    return await model_registry_service.activate_version(
        db, cid, version_id, actor=current_user
    )
