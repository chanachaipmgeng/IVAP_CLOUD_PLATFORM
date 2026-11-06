from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response

from app.core.dependencies import DBSession, require_permission
from app.core.exceptions import BadRequestException
from app.core.limiter import limiter
from app.models.user import User, UserRole
from app.schemas.api_key_schema import (
    ApiKeyCreate,
    ApiKeyCreatedResponse,
    ApiKeyListResponse,
    ApiKeyResponse,
)
from app.services import audit_service
from app.services.api_key_service import ApiKeyService

router = APIRouter(prefix="/api-keys", tags=["API Keys"])


@router.post("", response_model=ApiKeyCreatedResponse, status_code=201)
@limiter.limit("10/minute")
async def create_api_key(
    request: Request,
    response: Response,
    data: ApiKeyCreate,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
):
    if current_user.company_id is None and current_user.role != UserRole.SUPERADMIN:
        raise BadRequestException(detail="company_id is required")

    company_id = current_user.company_id
    if company_id is None:
        raise BadRequestException(
            detail="Superadmin must act within a company context to create API keys"
        )

    svc = ApiKeyService(db)
    row, raw_key = await svc.create(
        company_id=company_id,
        created_by=current_user.id,
        name=data.name,
        scopes=data.scopes,
    )
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="api_key.create",
        resource_type="api_key",
        resource_id=str(row.id),
        company_id=company_id,
        after_state={
            "name": row.name,
            "prefix": row.prefix,
            "scopes": row.scopes or [],
        },
    )
    return ApiKeyCreatedResponse(
        id=row.id,
        name=row.name,
        prefix=row.prefix,
        scopes=row.scopes or [],
        is_active=row.is_active,
        last_used_at=row.last_used_at,
        expires_at=row.expires_at,
        created_at=row.created_at,
        raw_key=raw_key,
    )


@router.get("", response_model=ApiKeyListResponse)
async def list_api_keys(
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
):
    if current_user.company_id is None:
        raise BadRequestException(detail="company_id is required")

    svc = ApiKeyService(db)
    keys = await svc.list_keys(current_user.company_id)
    return ApiKeyListResponse(items=[ApiKeyResponse.model_validate(k) for k in keys])


@router.delete("/{key_id}", response_model=ApiKeyResponse)
async def revoke_api_key(
    request: Request,
    key_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
):
    if current_user.company_id is None:
        raise BadRequestException(detail="company_id is required")

    svc = ApiKeyService(db)
    try:
        row = await svc.revoke(key_id, current_user.company_id)
    except ValueError as e:
        raise BadRequestException(detail=str(e)) from e
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="api_key.revoke",
        resource_type="api_key",
        resource_id=str(key_id),
        company_id=current_user.company_id,
        after_state={"name": row.name, "prefix": row.prefix},
    )
    return ApiKeyResponse.model_validate(row)
