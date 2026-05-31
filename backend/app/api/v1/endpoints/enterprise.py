"""Enterprise governance endpoints — saved views, exports, worker fleet, SSO."""

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select

from app.core.dependencies import (
    DBSession,
    RedisClient,
    require_permission,
    require_role,
    resolve_tenant_company_id,
)
from app.models.governance import SsoProvider
from app.models.user import User
from app.schemas.enterprise_governance_schema import (
    DataExportJobCreate,
    DataExportJobResponse,
    RbacMeResponse,
    SavedViewCreate,
    SavedViewResponse,
    SsoProviderCreate,
    SsoProviderResponse,
    TenantRoleResponse,
    WorkerNodeResponse,
)
from app.services import data_export_service, rbac_service, saved_view_service, worker_node_service
from app.services.redis_service import RedisService
from app.tasks.export_worker import EXPORT_WORKER_ENABLED

router = APIRouter(prefix="/enterprise", tags=["Enterprise"])


def _tenant_id(user: User, company_id: UUID | None) -> UUID:
    return resolve_tenant_company_id(user, company_id)


@router.get("/rbac/me", response_model=RbacMeResponse)
async def get_rbac_me(
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin", "user")),
):
    """Effective RBAC roles + permissions for the current user."""
    payload = await rbac_service.build_rbac_me_payload(db, current_user)
    return RbacMeResponse(**payload)


@router.get("/rbac/roles", response_model=list[TenantRoleResponse])
async def list_tenant_rbac_roles(
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
    company_id: UUID | None = Query(default=None),
):
    """List system roles + permissions for the tenant (read-only)."""
    cid = _tenant_id(current_user, company_id)
    rows = await rbac_service.list_tenant_roles_with_permissions(db, cid)
    return [
        TenantRoleResponse(
            id=role.id,
            code=role.code,
            name=role.name,
            is_system=role.is_system,
            permissions=perms,
        )
        for role, perms in rows
    ]


@router.get("/saved-views", response_model=list[SavedViewResponse])
async def list_saved_views(
    db: DBSession,
    current_user: User = Depends(require_role("company_admin", "user")),
    company_id: UUID | None = Query(default=None),
    page_key: str | None = Query(default=None),
):
    cid = _tenant_id(current_user, company_id)
    rows = await saved_view_service.list_saved_views(
        db, cid, current_user.id, page_key=page_key
    )
    return rows


@router.post("/saved-views", response_model=SavedViewResponse, status_code=201)
async def create_saved_view(
    data: SavedViewCreate,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _tenant_id(current_user, company_id)
    return await saved_view_service.create_saved_view(
        db,
        company_id=cid,
        user_id=current_user.id,
        page_key=data.page_key,
        name=data.name,
        filters=data.filters,
        is_shared=data.is_shared,
    )


@router.delete("/saved-views/{view_id}", status_code=204)
async def delete_saved_view(
    view_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_role("company_admin", "user")),
    company_id: UUID | None = Query(default=None),
):
    cid = _tenant_id(current_user, company_id)
    await saved_view_service.delete_saved_view(db, view_id, cid, current_user.id)


@router.get("/export-jobs", response_model=list[DataExportJobResponse])
async def list_export_jobs(
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
    company_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
):
    cid = _tenant_id(current_user, company_id)
    return await data_export_service.list_export_jobs(db, cid, limit=limit)


@router.post("/export-jobs", response_model=DataExportJobResponse, status_code=201)
async def create_export_job(
    data: DataExportJobCreate,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("settings:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _tenant_id(current_user, company_id)
    row = await data_export_service.create_export_job(
        db,
        company_id=cid,
        requested_by_user_id=current_user.id,
        export_type=data.export_type,
        filters=data.filter,
    )
    await db.commit()
    if EXPORT_WORKER_ENABLED:
        await RedisService(redis).enqueue_export_job(str(row.id))
    return row


@router.get("/export-jobs/{job_id}", response_model=DataExportJobResponse)
async def get_export_job(
    job_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _tenant_id(current_user, company_id)
    return await data_export_service.get_export_job(db, job_id, cid)


@router.get("/worker-nodes", response_model=list[WorkerNodeResponse])
async def list_worker_nodes(
    db: DBSession,
    redis: RedisClient,
    _: User = Depends(require_role("superadmin")),
    sync: bool = Query(default=True, description="Refresh from Redis heartbeats first"),
):
    if sync:
        await worker_node_service.sync_worker_nodes_from_redis(db, redis)
        await db.commit()
    return await worker_node_service.list_worker_nodes(db)


@router.get("/sso-providers", response_model=list[SsoProviderResponse])
async def list_sso_providers(
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _tenant_id(current_user, company_id)
    result = await db.execute(
        select(SsoProvider).where(SsoProvider.company_id == cid).order_by(SsoProvider.name)
    )
    return list(result.scalars().all())


@router.post("/sso-providers", response_model=SsoProviderResponse, status_code=201)
async def create_sso_provider(
    data: SsoProviderCreate,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _tenant_id(current_user, company_id)
    row = SsoProvider(
        id=uuid4(),
        company_id=cid,
        provider_type=data.provider_type,
        name=data.name,
        config=data.config,
        is_active=data.is_active,
    )
    db.add(row)
    await db.flush()
    return row
