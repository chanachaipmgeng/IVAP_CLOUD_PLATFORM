"""Enterprise governance endpoints — saved views, exports, worker fleet, SSO."""

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select

from app.core.dependencies import (
    CurrentUser,
    DBSession,
    RedisClient,
    require_permission,
    require_role,
    resolve_tenant_company_id,
)
from app.core.exceptions import (
    BadRequestException,
    ForbiddenException,
    NotFoundException,
)
from app.models.governance import SavedView, SsoProvider
from app.models.user import User
from app.schemas.enterprise_governance_schema import (
    DataExportJobCreate,
    DataExportJobResponse,
    ErasureRequestCreate,
    ErasureRequestResponse,
    IntegrationBulkRetryResponse,
    IntegrationDeliveryResponse,
    IntegrationEndpointCreate,
    IntegrationEndpointResponse,
    IntegrationEndpointUpdate,
    IntegrationTemplateResponse,
    IntegrationPreviewRequest,
    IntegrationPreviewResponse,
    IntegrationSendTestResponse,
    NotificationDeliveryResponse,
    PermissionCatalogResponse,
    QuotaDashboardResponse,
    RbacMeResponse,
    SavedViewCreate,
    SavedViewResponse,
    SsoProviderCreate,
    SsoProviderResponse,
    SsoProviderUpdate,
    TenantRoleCreate,
    TenantRoleResponse,
    TenantRoleUpdate,
    UsageDailyRow,
    UsageMeteringResponse,
    UserRoleAssignmentResponse,
    UserRoleAssignmentUpdate,
    WorkerNodeResponse,
)
from app.services import (
    audit_service,
    data_export_service,
    erasure_service,
    integration_media,
    integration_service,
    integration_template_service,
    notification_delivery_service,
    rbac_service,
    saved_view_service,
    usage_metering_service,
    worker_node_service,
)
from app.services.redis_service import RedisService
from app.tasks.export_worker import EXPORT_WORKER_ENABLED

router = APIRouter(prefix="/enterprise", tags=["Enterprise"])


def _assert_data_integration_enabled() -> None:
    if not integration_service.data_integration_enabled():
        raise BadRequestException(detail="Data integration is disabled")


SAVED_VIEW_PAGE_KEYS = frozenset({"events", "pipelines", "cameras"})
SAVED_VIEW_READ_PERM: dict[str, str] = {
    "events": "events:read",
    "pipelines": "pipelines:read",
    "cameras": "cameras:read",
}
SAVED_VIEW_WRITE_PERM: dict[str, str] = {
    "events": "events:write",
    "pipelines": "pipelines:write",
    "cameras": "cameras:write",
}


def _validate_saved_view_page_key(page_key: str) -> str:
    key = page_key.strip()
    if key not in SAVED_VIEW_PAGE_KEYS:
        raise BadRequestException(detail=f"Unsupported page_key: {page_key}")
    return key


async def _require_saved_view_read(db: DBSession, user: User, page_key: str) -> None:
    key = _validate_saved_view_page_key(page_key)
    perm = SAVED_VIEW_READ_PERM[key]
    if not await rbac_service.user_has_permission(db, user, perm):
        raise ForbiddenException(
            detail="Insufficient permission for saved views on this page"
        )


async def _require_saved_view_shared_write(
    db: DBSession, user: User, page_key: str
) -> None:
    key = _validate_saved_view_page_key(page_key)
    perm = SAVED_VIEW_WRITE_PERM[key]
    if not await rbac_service.user_has_permission(db, user, perm):
        raise ForbiddenException(detail=f"Shared saved views require {perm} permission")


def _tenant_id(user: User, company_id: UUID | None) -> UUID:
    return resolve_tenant_company_id(user, company_id)


def _role_response(role, perms: list[str]) -> TenantRoleResponse:
    return TenantRoleResponse(
        id=role.id,
        code=role.code,
        name=role.name,
        is_system=role.is_system,
        permissions=perms,
        description=role.description,
    )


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
    return [_role_response(role, perms) for role, perms in rows]


@router.get("/rbac/permissions", response_model=PermissionCatalogResponse)
async def list_rbac_permissions(
    _: User = Depends(require_permission("settings:write")),
):
    """Catalog of permission strings available for custom roles."""
    return PermissionCatalogResponse(permissions=rbac_service.list_known_permissions())


@router.post("/rbac/roles", response_model=TenantRoleResponse, status_code=201)
async def create_tenant_rbac_role(
    request: Request,
    data: TenantRoleCreate,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _tenant_id(current_user, company_id)
    try:
        role, perms = await rbac_service.create_custom_role(
            db,
            cid,
            code=data.code,
            name=data.name,
            permissions=data.permissions,
            description=data.description,
        )
    except ValueError as exc:
        raise BadRequestException(detail=str(exc)) from exc
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="rbac_role.create",
        resource_type="rbac_role",
        resource_id=str(role.id),
        company_id=cid,
        after_state={
            "code": data.code,
            "name": data.name,
            "permissions": list(data.permissions or []),
        },
    )
    return _role_response(role, perms)


@router.put("/rbac/roles/{role_id}", response_model=TenantRoleResponse)
async def update_tenant_rbac_role(
    request: Request,
    role_id: UUID,
    data: TenantRoleUpdate,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _tenant_id(current_user, company_id)
    try:
        role, perms = await rbac_service.update_custom_role(
            db,
            cid,
            role_id,
            name=data.name,
            description=data.description,
            permissions=data.permissions,
        )
    except LookupError as exc:
        raise NotFoundException(detail=str(exc)) from exc
    except ValueError as exc:
        raise BadRequestException(detail=str(exc)) from exc
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="rbac_role.update",
        resource_type="rbac_role",
        resource_id=str(role_id),
        company_id=cid,
        detail=data.model_dump(exclude_unset=True, mode="json"),
    )
    return _role_response(role, perms)


@router.delete("/rbac/roles/{role_id}", status_code=204)
async def delete_tenant_rbac_role(
    request: Request,
    role_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _tenant_id(current_user, company_id)
    try:
        await rbac_service.delete_custom_role(db, cid, role_id)
    except LookupError as exc:
        raise NotFoundException(detail=str(exc)) from exc
    except ValueError as exc:
        raise BadRequestException(detail=str(exc)) from exc
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="rbac_role.delete",
        resource_type="rbac_role",
        resource_id=str(role_id),
        company_id=cid,
    )


@router.get(
    "/rbac/users/{user_id}/assignment", response_model=UserRoleAssignmentResponse
)
async def get_user_tenant_role_assignment(
    user_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("users:read")),
    company_id: UUID | None = Query(default=None),
):
    from app.models.user import User as UserModel

    cid = _tenant_id(current_user, company_id)
    user = (
        await db.execute(select(UserModel).where(UserModel.id == user_id))
    ).scalar_one_or_none()
    if user is None or user.company_id != cid:
        raise NotFoundException(detail="User not found")
    role_id = await rbac_service.get_user_assigned_role_id(db, user_id, cid)
    if role_id is None:
        await rbac_service.sync_user_role_assignment(db, user)
        role_id = await rbac_service.get_user_assigned_role_id(db, user_id, cid)
    if role_id is None:
        raise NotFoundException(detail="No role assignment")
    codes = await rbac_service.get_assigned_role_codes(db, user)
    return UserRoleAssignmentResponse(
        user_id=user_id,
        role_id=role_id,
        role_code=sorted(codes)[0] if codes else user.role,
    )


@router.put(
    "/rbac/users/{user_id}/assignment", response_model=UserRoleAssignmentResponse
)
async def assign_user_tenant_role(
    request: Request,
    user_id: UUID,
    data: UserRoleAssignmentUpdate,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("users:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _tenant_id(current_user, company_id)
    if current_user.id == user_id:
        raise ForbiddenException(detail="Cannot change your own role")
    try:
        user = await rbac_service.assign_user_to_role_id(db, user_id, data.role_id, cid)
    except LookupError as exc:
        raise NotFoundException(detail=str(exc)) from exc
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="rbac_role.assign",
        resource_type="user",
        resource_id=str(user_id),
        company_id=cid,
        after_state={"role_id": str(data.role_id)},
    )
    from app.services import current_user_cache

    await current_user_cache.invalidate_cached_user(redis, user.id)
    role_id = await rbac_service.get_user_assigned_role_id(db, user.id, cid)
    codes = await rbac_service.get_assigned_role_codes(db, user)
    return UserRoleAssignmentResponse(
        user_id=user.id,
        role_id=role_id or data.role_id,
        role_code=sorted(codes)[0] if codes else user.role,
    )


@router.get("/saved-views", response_model=list[SavedViewResponse])
async def list_saved_views(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
    page_key: str = Query(..., min_length=1, max_length=64),
):
    await _require_saved_view_read(db, current_user, page_key)
    cid = _tenant_id(current_user, company_id)
    rows = await saved_view_service.list_saved_views(
        db, cid, current_user.id, page_key=page_key
    )
    return rows


@router.post("/saved-views", response_model=SavedViewResponse, status_code=201)
async def create_saved_view(
    data: SavedViewCreate,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    page_key = _validate_saved_view_page_key(data.page_key)
    await _require_saved_view_read(db, current_user, page_key)
    cid = _tenant_id(current_user, company_id)
    if data.is_shared:
        await _require_saved_view_shared_write(db, current_user, page_key)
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
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    cid = _tenant_id(current_user, company_id)
    result = await db.execute(
        select(SavedView).where(
            SavedView.id == view_id,
            SavedView.company_id == cid,
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise NotFoundException(detail="Saved view not found")
    await _require_saved_view_read(db, current_user, row.page_key)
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
        select(SsoProvider)
        .where(SsoProvider.company_id == cid)
        .order_by(SsoProvider.name)
    )
    return list(result.scalars().all())


@router.post("/sso-providers", response_model=SsoProviderResponse, status_code=201)
async def create_sso_provider(
    request: Request,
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
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="sso_provider.create",
        resource_type="sso_provider",
        resource_id=str(row.id),
        company_id=cid,
        after_state={
            "name": data.name,
            "provider_type": data.provider_type,
            "is_active": data.is_active,
        },
    )
    return row


async def _get_sso_provider(
    db: DBSession, company_id: UUID, provider_id: UUID
) -> SsoProvider:
    result = await db.execute(
        select(SsoProvider).where(
            SsoProvider.id == provider_id,
            SsoProvider.company_id == company_id,
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise NotFoundException(detail="SSO provider not found")
    return row


@router.put("/sso-providers/{provider_id}", response_model=SsoProviderResponse)
async def update_sso_provider(
    request: Request,
    provider_id: UUID,
    data: SsoProviderUpdate,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _tenant_id(current_user, company_id)
    row = await _get_sso_provider(db, cid, provider_id)
    update_data = data.model_dump(exclude_unset=True)
    config = update_data.pop("config", None)
    for field, value in update_data.items():
        setattr(row, field, value)
    if config is not None:
        incoming = dict(config)
        secret = incoming.get("client_secret")
        if secret is None or (isinstance(secret, str) and not secret.strip()):
            incoming.pop("client_secret", None)
        row.config = {**(row.config or {}), **incoming}
    await db.flush()
    await db.refresh(row)
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="sso_provider.update",
        resource_type="sso_provider",
        resource_id=str(provider_id),
        company_id=cid,
        detail=data.model_dump(exclude_unset=True, mode="json"),
    )
    return row


@router.delete("/sso-providers/{provider_id}", status_code=204)
async def delete_sso_provider(
    request: Request,
    provider_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _tenant_id(current_user, company_id)
    row = await _get_sso_provider(db, cid, provider_id)
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="sso_provider.delete",
        resource_type="sso_provider",
        resource_id=str(provider_id),
        company_id=cid,
        before_state={"name": row.name, "provider_type": row.provider_type},
    )
    await db.delete(row)
    await db.flush()


@router.get(
    "/notification-deliveries", response_model=list[NotificationDeliveryResponse]
)
async def list_all_notification_deliveries(
    db: DBSession,
    current_user: User = Depends(require_permission("settings:read")),
    company_id: UUID | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
):
    """Phase 5: Global view of notification delivery logs for the tenant."""
    cid = _tenant_id(current_user, company_id)
    return await notification_delivery_service.list_all_deliveries(db, cid, limit=limit)


@router.get("/integrations", response_model=list[IntegrationEndpointResponse])
async def list_integrations(
    db: DBSession,
    current_user: User = Depends(
        require_permission("integrations:read", "settings:read")
    ),
    company_id: UUID | None = Query(default=None),
    include_disabled: bool = Query(default=False),
):
    _assert_data_integration_enabled()
    cid = _tenant_id(current_user, company_id)
    return await integration_service.list_endpoints(
        db, cid, include_disabled=include_disabled
    )


# NOTE: /integrations/templates and /integrations/deliveries* routes MUST be
# registered before /integrations/{integration_id} so FastAPI does not swallow
# those path segments as a UUID.
@router.get(
    "/integrations/templates",
    response_model=list[IntegrationTemplateResponse],
)
async def list_integration_templates(
    current_user: User = Depends(
        require_permission("integrations:read", "settings:read")
    ),
):
    del current_user
    _assert_data_integration_enabled()
    return integration_template_service.list_integration_templates()


@router.get(
    "/integrations/deliveries",
    response_model=list[IntegrationDeliveryResponse],
)
async def list_integration_deliveries(
    db: DBSession,
    current_user: User = Depends(
        require_permission(
            "integrations:deliveries:read",
            "integrations:read",
            "settings:read",
        )
    ),
    company_id: UUID | None = Query(default=None),
    integration_id: UUID | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
):
    _assert_data_integration_enabled()
    cid = _tenant_id(current_user, company_id)
    return await integration_service.list_deliveries(
        db,
        cid,
        endpoint_id=integration_id,
        status=status,
        limit=limit,
    )


@router.post(
    "/integrations/deliveries/retry-bulk",
    response_model=IntegrationBulkRetryResponse,
)
async def retry_integration_deliveries_bulk(
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(
        require_permission("integrations:write", "settings:write")
    ),
    company_id: UUID | None = Query(default=None),
    integration_id: UUID | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
):
    _assert_data_integration_enabled()
    cid = _tenant_id(current_user, company_id)
    rows = await integration_service.list_deliveries(
        db,
        cid,
        endpoint_id=integration_id,
        status=status,
        limit=limit,
    )
    retried = 0
    retried_rows = []
    for row in rows:
        if str(row.status or "").strip().lower() not in {"failed", "dead_letter"}:
            continue
        await integration_service.retry_delivery(db, row)
        retried += 1
        retried_rows.append(row)
    await db.commit()
    for row in retried_rows:
        await integration_service.enqueue_delivery(db, redis, row)
    return IntegrationBulkRetryResponse(
        retried_count=retried,
        considered_count=len(rows),
    )


@router.post(
    "/integrations/deliveries/{delivery_id}/retry",
    response_model=IntegrationDeliveryResponse,
)
async def retry_integration_delivery(
    delivery_id: UUID,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(
        require_permission("integrations:write", "settings:write")
    ),
    company_id: UUID | None = Query(default=None),
):
    _assert_data_integration_enabled()
    cid = _tenant_id(current_user, company_id)
    delivery = await integration_service.get_delivery(db, cid, delivery_id)
    row = await integration_service.retry_delivery(db, delivery)
    await db.commit()
    await db.refresh(row)
    await integration_service.enqueue_delivery(db, redis, row)
    return row


@router.get(
    "/integrations/{integration_id}", response_model=IntegrationEndpointResponse
)
async def get_integration(
    integration_id: UUID,
    db: DBSession,
    current_user: User = Depends(
        require_permission("integrations:read", "settings:read")
    ),
    company_id: UUID | None = Query(default=None),
):
    _assert_data_integration_enabled()
    cid = _tenant_id(current_user, company_id)
    return await integration_service.get_endpoint(db, cid, integration_id)


@router.post(
    "/integrations", response_model=IntegrationEndpointResponse, status_code=201
)
async def create_integration(
    data: IntegrationEndpointCreate,
    db: DBSession,
    current_user: User = Depends(
        require_permission("integrations:write", "settings:write")
    ),
    company_id: UUID | None = Query(default=None),
):
    _assert_data_integration_enabled()
    cid = _tenant_id(current_user, company_id)
    try:
        row = await integration_service.create_endpoint(
            db,
            company_id=cid,
            name=data.name,
            endpoint_url=data.endpoint_url,
            enabled=data.enabled,
            auth_type=data.auth_type,
            auth_config=data.auth_config,
            custom_headers=data.custom_headers,
            event_filter=data.event_filter,
            mapping_profile=data.mapping_profile,
            payload_mode=data.payload_mode,
            timeout_seconds=data.timeout_seconds,
            max_attempts=data.max_attempts,
            backoff_seconds=data.backoff_seconds,
            rate_limit_rps=data.rate_limit_rps,
            contract_version=data.contract_version,
            batch_enabled=data.batch_enabled,
            batch_max_events=data.batch_max_events,
            batch_flush_seconds=data.batch_flush_seconds,
            transport_type=data.transport_type,
            transport_config=data.transport_config,
            media_delivery_mode=data.media_delivery_mode,
        )
    except ValueError as exc:
        raise BadRequestException(detail=str(exc)) from exc
    await db.commit()
    await db.refresh(row)
    return row


@router.patch(
    "/integrations/{integration_id}", response_model=IntegrationEndpointResponse
)
async def update_integration(
    integration_id: UUID,
    data: IntegrationEndpointUpdate,
    db: DBSession,
    current_user: User = Depends(
        require_permission("integrations:write", "settings:write")
    ),
    company_id: UUID | None = Query(default=None),
):
    _assert_data_integration_enabled()
    cid = _tenant_id(current_user, company_id)
    endpoint = await integration_service.get_endpoint(db, cid, integration_id)
    try:
        row = await integration_service.update_endpoint(
            db,
            endpoint,
            name=data.name,
            endpoint_url=data.endpoint_url,
            enabled=data.enabled,
            auth_type=data.auth_type,
            auth_config=data.auth_config,
            custom_headers=data.custom_headers,
            event_filter=data.event_filter,
            mapping_profile=data.mapping_profile,
            payload_mode=data.payload_mode,
            timeout_seconds=data.timeout_seconds,
            max_attempts=data.max_attempts,
            backoff_seconds=data.backoff_seconds,
            rate_limit_rps=data.rate_limit_rps,
            contract_version=data.contract_version,
            batch_enabled=data.batch_enabled,
            batch_max_events=data.batch_max_events,
            batch_flush_seconds=data.batch_flush_seconds,
            transport_type=data.transport_type,
            transport_config=data.transport_config,
            media_delivery_mode=data.media_delivery_mode,
        )
    except ValueError as exc:
        raise BadRequestException(detail=str(exc)) from exc
    await db.commit()
    await db.refresh(row)
    return row


@router.delete("/integrations/{integration_id}", status_code=204)
async def delete_integration(
    integration_id: UUID,
    db: DBSession,
    current_user: User = Depends(
        require_permission("integrations:write", "settings:write")
    ),
    company_id: UUID | None = Query(default=None),
):
    _assert_data_integration_enabled()
    cid = _tenant_id(current_user, company_id)
    endpoint = await integration_service.get_endpoint(db, cid, integration_id)
    await integration_service.delete_endpoint(db, endpoint)
    await db.commit()


@router.post(
    "/integrations/{integration_id}/preview",
    response_model=IntegrationPreviewResponse,
)
async def preview_integration_payload(
    integration_id: UUID,
    data: IntegrationPreviewRequest,
    db: DBSession,
    current_user: User = Depends(
        require_permission("integrations:read", "settings:read")
    ),
    company_id: UUID | None = Query(default=None),
):
    _assert_data_integration_enabled()
    cid = _tenant_id(current_user, company_id)
    endpoint = await integration_service.get_endpoint(db, cid, integration_id)
    event = await integration_service.resolve_preview_event(db, cid, data.event_id)
    canonical_payload, outbound_payload = integration_service.build_outbound_payload(
        event, endpoint
    )
    return IntegrationPreviewResponse(
        event_id=event.id,
        canonical_payload=canonical_payload,
        outbound_payload=outbound_payload,
    )


@router.post(
    "/integrations/{integration_id}/test-send",
    response_model=IntegrationSendTestResponse,
)
async def send_test_integration_payload(
    integration_id: UUID,
    data: IntegrationPreviewRequest,
    db: DBSession,
    current_user: User = Depends(
        require_permission("integrations:write", "settings:write")
    ),
    company_id: UUID | None = Query(default=None),
):
    _assert_data_integration_enabled()
    cid = _tenant_id(current_user, company_id)
    endpoint = await integration_service.get_endpoint(db, cid, integration_id)
    event = await integration_service.resolve_preview_event(db, cid, data.event_id)
    _, outbound_payload = integration_service.build_outbound_payload(event, endpoint)
    (
        outbound_payload,
        media_attachments,
    ) = await integration_media.prepare_outbound_media(
        event, endpoint, outbound_payload
    )
    body = (
        __import__("json")
        .dumps(outbound_payload, separators=(",", ":"), ensure_ascii=False)
        .encode("utf-8")
    )
    idem = integration_service.build_idempotency_key(event, endpoint.id)
    (
        ok,
        status_code,
        body_snippet,
        error_detail,
        latency,
    ) = await integration_service.send_outbound_delivery(
        endpoint,
        body=body,
        payload=outbound_payload,
        idempotency_key=idem,
        media_attachments=media_attachments,
        media_delivery_mode=getattr(endpoint, "media_delivery_mode", "url"),
    )
    return IntegrationSendTestResponse(
        success=ok,
        status_code=status_code,
        latency_ms=round(latency, 2),
        detail=None if ok else (error_detail or body_snippet or "Delivery failed"),
        event_id=event.id,
    )


# ── Usage metering / quota dashboard ──


@router.get("/usage/dashboard", response_model=QuotaDashboardResponse)
async def usage_quota_dashboard(
    db: DBSession,
    current_user: User = Depends(require_permission("settings:read")),
    company_id: UUID | None = Query(default=None),
):
    """Lightweight current-month usage vs soft/hard limits (admin card / FE)."""
    cid = _tenant_id(current_user, company_id)
    return await usage_metering_service.build_quota_dashboard(db, cid)


@router.get("/usage", response_model=UsageMeteringResponse)
async def get_usage_metering(
    db: DBSession,
    current_user: User = Depends(require_permission("settings:read")),
    company_id: UUID | None = Query(default=None),
    limit: int = Query(default=31, ge=1, le=90),
):
    cid = _tenant_id(current_user, company_id)
    verdict = await usage_metering_service.check_usage_quotas(db, cid)
    daily_rows = await usage_metering_service.list_daily_usage(db, cid, limit=limit)
    return UsageMeteringResponse(
        company_id=cid,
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


# ── PDPA erasure requests ──


@router.get("/erasure-requests", response_model=list[ErasureRequestResponse])
async def list_erasure_requests(
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
    company_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
):
    cid = _tenant_id(current_user, company_id)
    return await erasure_service.list_erasure_requests(db, cid, limit=limit)


@router.post(
    "/erasure-requests", response_model=ErasureRequestResponse, status_code=201
)
async def create_erasure_request(
    data: ErasureRequestCreate,
    request: Request,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _tenant_id(current_user, company_id)
    return await erasure_service.create_erasure_request(
        db,
        company_id=cid,
        requested_by=current_user,
        scope=data.scope,
        subject_user_id=data.subject_user_id,
        reason=data.reason,
        request=request,
    )


@router.get("/erasure-requests/{request_id}", response_model=ErasureRequestResponse)
async def get_erasure_request(
    request_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _tenant_id(current_user, company_id)
    return await erasure_service.get_erasure_request(db, request_id, cid)


@router.post(
    "/erasure-requests/{request_id}/approve",
    response_model=ErasureRequestResponse,
)
async def approve_erasure_request(
    request_id: UUID,
    request: Request,
    db: DBSession,
    current_user: User = Depends(require_permission("settings:write")),
    company_id: UUID | None = Query(default=None),
    reject: bool = Query(default=False),
):
    cid = _tenant_id(current_user, company_id)
    return await erasure_service.approve_erasure_request(
        db,
        request_id,
        cid,
        approver=current_user,
        request=request,
        reject=reject,
    )


@router.post(
    "/erasure-requests/{request_id}/execute",
    response_model=ErasureRequestResponse,
)
async def execute_erasure_request(
    request_id: UUID,
    request: Request,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("settings:write")),
    company_id: UUID | None = Query(default=None),
):
    cid = _tenant_id(current_user, company_id)
    return await erasure_service.execute_erasure_request(
        db,
        request_id,
        cid,
        actor=current_user,
        request=request,
        redis=redis,
    )
