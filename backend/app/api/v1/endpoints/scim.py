"""SCIM 2.0 Users subset (create / update / deactivate / list / get).

Auth: Bearer JWT with ``users:write`` **or** API key (``Authorization: Bearer aiv_…``
/ ``X-API-Key``) whose scopes include ``scim``, ``users:write``, or ``*``.
"""

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import DBSession, get_current_user, get_db, get_redis
from app.core.exceptions import (
    ForbiddenException,
    UnauthorizedException,
)
from app.core.limiter import limiter
from app.models.user import User
from app.schemas.scim_schema import (
    ScimListResponse,
    ScimPatchRequest,
    ScimUserCreate,
    ScimUserReplace,
    ScimUserResource,
)
from app.services import audit_service, rbac_service, scim_service
from app.services.api_key_service import ApiKeyService

router = APIRouter(prefix="/scim/v2", tags=["SCIM"])

_API_KEY_SCIM_SCOPES = frozenset({"scim", "users:write", "*"})


@dataclass
class ScimPrincipal:
    company_id: UUID
    actor_user: User | None
    actor_label: str
    via: str  # "bearer" | "api_key"


async def get_scim_principal(
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis=Depends(get_redis),
    authorization: Annotated[str | None, Header()] = None,
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> ScimPrincipal:
    raw_key = x_api_key
    if authorization and authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ").strip()
        if token.startswith("aiv_"):
            raw_key = token
        else:
            user = await get_current_user(
                request,
                authorization=authorization,
                db=db,
                redis=redis,
            )
            if not await rbac_service.user_has_any_permission(db, user, "users:write"):
                raise ForbiddenException(
                    detail="Missing permission. Required one of: users:write"
                )
            if user.company_id is None:
                raise ForbiddenException(
                    detail="SCIM requires a tenant-scoped principal"
                )
            return ScimPrincipal(
                company_id=user.company_id,
                actor_user=user,
                actor_label=user.email,
                via="bearer",
            )

    if not raw_key:
        raise UnauthorizedException(detail="Missing SCIM credentials")

    svc = ApiKeyService(db)
    row = await svc.validate(raw_key)
    if row is None:
        raise UnauthorizedException(detail="Invalid API key")
    scopes = set(row.scopes or [])
    # Empty scopes = unrestricted key (create default) — allow SCIM.
    if scopes and not (scopes & _API_KEY_SCIM_SCOPES):
        raise ForbiddenException(detail="API key missing scim or users:write scope")
    return ScimPrincipal(
        company_id=row.company_id,
        actor_user=None,
        actor_label=f"api_key:{row.prefix}",
        via="api_key",
    )


ScimAuth = Annotated[ScimPrincipal, Depends(get_scim_principal)]


@router.get("/Users", response_model=ScimListResponse)
@limiter.limit("60/minute")
async def scim_list_users(
    request: Request,
    response: Response,
    db: DBSession,
    principal: ScimAuth,
    filter: str | None = Query(default=None, alias="filter"),
    startIndex: int = Query(default=1, ge=1),
    count: int = Query(default=50, ge=1, le=200),
):
    return await scim_service.list_users(
        db,
        principal.company_id,
        filter_expr=filter,
        start_index=startIndex,
        count=count,
    )


@router.get("/Users/{user_id}", response_model=ScimUserResource)
@limiter.limit("60/minute")
async def scim_get_user(
    request: Request,
    response: Response,
    user_id: UUID,
    db: DBSession,
    principal: ScimAuth,
):
    return await scim_service.get_user(db, principal.company_id, user_id)


@router.post("/Users", response_model=ScimUserResource, status_code=201)
@limiter.limit("30/minute")
async def scim_create_user(
    request: Request,
    response: Response,
    data: ScimUserCreate,
    db: DBSession,
    principal: ScimAuth,
):
    resource = await scim_service.create_user(db, principal.company_id, data)
    await audit_service.record(
        db,
        request=request,
        actor=principal.actor_user,
        action="scim.user.create",
        resource_type="user",
        resource_id=str(resource.id),
        company_id=principal.company_id,
        after_state={
            "userName": resource.userName,
            "active": resource.active,
            "via": principal.via,
            "actor": principal.actor_label,
        },
    )
    return resource


@router.put("/Users/{user_id}", response_model=ScimUserResource)
@limiter.limit("30/minute")
async def scim_replace_user(
    request: Request,
    response: Response,
    user_id: UUID,
    data: ScimUserReplace,
    db: DBSession,
    principal: ScimAuth,
):
    resource = await scim_service.replace_user(db, principal.company_id, user_id, data)
    await audit_service.record(
        db,
        request=request,
        actor=principal.actor_user,
        action="scim.user.replace",
        resource_type="user",
        resource_id=str(user_id),
        company_id=principal.company_id,
        after_state={
            "userName": resource.userName,
            "active": resource.active,
            "via": principal.via,
            "actor": principal.actor_label,
        },
    )
    return resource


@router.patch("/Users/{user_id}", response_model=ScimUserResource)
@limiter.limit("30/minute")
async def scim_patch_user(
    request: Request,
    response: Response,
    user_id: UUID,
    data: ScimPatchRequest,
    db: DBSession,
    principal: ScimAuth,
):
    resource = await scim_service.patch_user(db, principal.company_id, user_id, data)
    await audit_service.record(
        db,
        request=request,
        actor=principal.actor_user,
        action="scim.user.patch",
        resource_type="user",
        resource_id=str(user_id),
        company_id=principal.company_id,
        after_state={
            "active": resource.active,
            "via": principal.via,
            "actor": principal.actor_label,
        },
    )
    return resource
