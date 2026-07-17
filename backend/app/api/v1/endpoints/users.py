from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, UploadFile, Response
from fastapi.responses import JSONResponse

from app.core.dependencies import CurrentUser, DBSession, RedisClient, require_permission
from app.core.exceptions import BadRequestException, ForbiddenException
from app.core.limiter import limiter
from app.models.user import User, UserRole
from app.schemas.user_schema import UserCreate, UserListResponse, UserResponse, UserSelfUpdate, UserUpdate
from app.services import audit_service, user_service
from app.services.user_service import FaceEnrollQueued

router = APIRouter(prefix="/users", tags=["Users"])

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


@router.post("", response_model=UserResponse, status_code=201)
@limiter.limit("10/minute")
async def create_user(
    request: Request,
    response: Response,
    data: UserCreate,
    db: DBSession,
    current_user: User = Depends(require_permission("users:write")),
):
    if current_user.role == UserRole.COMPANY_ADMIN:
        data.company_id = current_user.company_id
        if data.role == "superadmin":
            raise ForbiddenException(detail="Cannot create superadmin accounts")

    user = await user_service.create_user(db, data, current_user)
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="user.create",
        resource_type="user",
        resource_id=str(user.id),
        company_id=user.company_id,
        after_state={
            "email": user.email,
            "role": str(user.role),
            "full_name": user.full_name,
        },
    )
    return await user_service.enrich_user_response(db, user)


@router.get("", response_model=UserListResponse)
async def list_users(
    db: DBSession,
    current_user: User = Depends(require_permission("users:read")),
    company_id: UUID | None = Query(default=None),
    q: str | None = Query(default=None, description="Search users by name or email"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
):
    resolved_company_id = company_id
    if current_user.role == UserRole.COMPANY_ADMIN:
        resolved_company_id = current_user.company_id
    elif current_user.role == UserRole.SUPERADMIN and company_id is None:
        from app.core.exceptions import BadRequestException
        raise BadRequestException(detail="company_id is required for superadmin")

    users, total = await user_service.get_users_by_company(
        db, resolved_company_id, skip, limit, q
    )
    return UserListResponse(
        items=await user_service.enrich_user_responses(db, users),
        total=total,
    )


@router.get("/me/preferences", response_model=dict)
async def get_my_preferences(
    current_user: CurrentUser,
    db: DBSession,
) -> dict:
    return current_user.ui_preferences or {}


@router.put("/me/preferences", response_model=dict)
async def update_my_preferences(
    body: dict,
    current_user: CurrentUser,
    db: DBSession,
) -> dict:
    current_user.ui_preferences = {**(current_user.ui_preferences or {}), **body}
    await db.flush()
    await db.refresh(current_user)
    return current_user.ui_preferences or {}


@router.put("/me", response_model=UserResponse)
async def update_my_profile(
    request: Request,
    data: UserSelfUpdate,
    db: DBSession,
    redis: RedisClient,
    current_user: CurrentUser,
) -> UserResponse:
    update_payload = UserUpdate(full_name=data.full_name)
    if data.employee_profile is not None:
        update_payload = UserUpdate(
            full_name=data.full_name,
            employee_profile=data.employee_profile,
        )
    user = await user_service.update_user(
        db,
        current_user.id,
        update_payload,
        current_user,
        redis,
    )
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="user.update_self",
        resource_type="user",
        resource_id=str(current_user.id),
        company_id=user.company_id,
        detail={
            "full_name": data.full_name,
            "employee_profile": (
                data.employee_profile.model_dump(exclude_unset=True)
                if data.employee_profile is not None
                else None
            ),
        },
    )
    return await user_service.enrich_user_response(db, user)


@router.post("/me/avatar", response_model=UserResponse)
@limiter.limit("20/minute")
async def upload_my_avatar(
    request: Request,
    response: Response,
    file: UploadFile,
    db: DBSession,
    redis: RedisClient,
    current_user: CurrentUser,
) -> UserResponse:
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise BadRequestException(
            detail=f"Invalid file type '{file.content_type}'. Allowed: JPEG, PNG, WebP"
        )
    image_data = await file.read()
    if len(image_data) > 5 * 1024 * 1024:
        raise BadRequestException(detail="File size exceeds 5MB limit")
    user = await user_service.upload_user_avatar(
        db,
        current_user.id,
        image_data,
        file.filename or "avatar.jpg",
        current_user,
        redis,
    )
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="user.avatar_upload_self",
        resource_type="user",
        resource_id=str(current_user.id),
        company_id=user.company_id,
    )
    return await user_service.enrich_user_response(db, user)


@router.delete("/me/avatar", response_model=UserResponse)
async def delete_my_avatar(
    db: DBSession,
    redis: RedisClient,
    current_user: CurrentUser,
) -> UserResponse:
    user = await user_service.delete_user_avatar(
        db,
        current_user.id,
        current_user,
        redis,
    )
    return await user_service.enrich_user_response(db, user)


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    user = await user_service.get_user_by_id(db, user_id)

    if current_user.role == UserRole.COMPANY_ADMIN and user.company_id != current_user.company_id:
        raise ForbiddenException(detail="Cannot view users from another company")
    if current_user.role == UserRole.USER and user.id != current_user.id:
        raise ForbiddenException(detail="Cannot view other users")

    return await user_service.enrich_user_response(db, user)


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    request: Request,
    user_id: UUID,
    data: UserUpdate,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("users:write")),
):
    user = await user_service.update_user(db, user_id, data, current_user, redis)
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="user.update",
        resource_type="user",
        resource_id=str(user_id),
        company_id=user.company_id,
        detail=data.model_dump(exclude_unset=True, exclude={"password"}, mode="json"),
    )
    return await user_service.enrich_user_response(db, user)


@router.delete("/{user_id}", response_model=UserResponse)
async def deactivate_user(
    request: Request,
    user_id: UUID,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("users:write")),
):
    user = await user_service.soft_delete_user(db, user_id, current_user, redis)
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="user.deactivate",
        resource_type="user",
        resource_id=str(user_id),
        company_id=user.company_id,
    )
    return await user_service.enrich_user_response(db, user)


@router.post("/{user_id}/face", response_model=UserResponse)
@router.post("/{user_id}/face/enroll", response_model=UserResponse)
@limiter.limit("20/minute")
async def upload_face(
    request: Request,
    response: Response,
    user_id: UUID,
    file: UploadFile,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("users:write")),
):
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise BadRequestException(
            detail=f"Invalid file type '{file.content_type}'. Allowed: JPEG, PNG, WebP"
        )

    image_data = await file.read()
    if len(image_data) > 10 * 1024 * 1024:
        raise BadRequestException(detail="File size exceeds 10MB limit")

    result = await user_service.upload_face_embedding(
        db,
        user_id,
        image_data,
        current_user,
        redis,
    )
    if isinstance(result, FaceEnrollQueued):
        enriched = await user_service.enrich_user_response(db, result.user)
        body = enriched.model_dump(mode="json")
        body["status"] = "queued"
        body["job_id"] = result.job_id
        body["message"] = (
            "Face enrollment queued; the AI worker will update this user shortly."
        )
        return JSONResponse(status_code=202, content=body)
    return await user_service.enrich_user_response(db, result)


@router.delete("/{user_id}/face", response_model=UserResponse)
async def clear_face_embedding(
    user_id: UUID,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("users:write")),
):
    user = await user_service.clear_face_embedding(db, user_id, current_user, redis)
    return await user_service.enrich_user_response(db, user)


@router.post("/{user_id}/avatar", response_model=UserResponse)
@limiter.limit("20/minute")
async def upload_user_avatar(
    request: Request,
    response: Response,
    user_id: UUID,
    file: UploadFile,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("users:write")),
):
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise BadRequestException(
            detail=f"Invalid file type '{file.content_type}'. Allowed: JPEG, PNG, WebP"
        )
    image_data = await file.read()
    if len(image_data) > 5 * 1024 * 1024:
        raise BadRequestException(detail="File size exceeds 5MB limit")
    user = await user_service.upload_user_avatar(
        db,
        user_id,
        image_data,
        file.filename or "avatar.jpg",
        current_user,
        redis,
    )
    await audit_service.record(
        db,
        request=request,
        actor=current_user,
        action="user.avatar_upload",
        resource_type="user",
        resource_id=str(user_id),
        company_id=user.company_id,
    )
    return await user_service.enrich_user_response(db, user)


@router.delete("/{user_id}/avatar", response_model=UserResponse)
async def delete_user_avatar(
    user_id: UUID,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("users:write")),
):
    user = await user_service.delete_user_avatar(db, user_id, current_user, redis)
    return await user_service.enrich_user_response(db, user)
