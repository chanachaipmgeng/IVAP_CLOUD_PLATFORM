from fastapi import APIRouter, Depends, Request

from app.core.dependencies import CurrentUser, DBSession, require_role
from app.services.feature_flags import feature_flags
from app.core.limiter import limiter
from app.models.user import User
from app.schemas.auth_public_schema import (
    AccessRequestBody,
    AuthPublicMessageResponse,
    ForgotPasswordBody,
)
from app.schemas.user_schema import Token, UserCreate, UserLogin, UserResponse, ChangePasswordRequest
from app.services import auth_public_service, user_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=Token)
@limiter.limit("5/minute")
async def login(request: Request, data: UserLogin, db: DBSession):
    return await user_service.authenticate_user(db, data.email, data.password)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=201,
)
@limiter.limit("10/minute")
async def register(
    request: Request,
    data: UserCreate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin")),
):
    return await user_service.create_user(db, data, current_user)


@router.post(
    "/access-request",
    response_model=AuthPublicMessageResponse,
    status_code=202,
)
@limiter.limit("5/minute")
async def request_platform_access(
    request: Request,
    data: AccessRequestBody,
    db: DBSession,
):
    """Public: request IVAP tenant access (logged for platform admins)."""
    payload = await auth_public_service.submit_access_request(db, data, request)
    return AuthPublicMessageResponse(**payload)


@router.post(
    "/forgot-password",
    response_model=AuthPublicMessageResponse,
    status_code=202,
)
@limiter.limit("5/minute")
async def forgot_password(
    request: Request,
    data: ForgotPasswordBody,
    db: DBSession,
):
    """Public: password reset request (always returns generic success message)."""
    payload = await auth_public_service.submit_forgot_password(db, data, request)
    return AuthPublicMessageResponse(**payload)


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: CurrentUser):
    return UserResponse.from_user(current_user)


@router.post("/change-password", response_model=UserResponse)
async def change_password(
    data: ChangePasswordRequest,
    db: DBSession,
    current_user: CurrentUser,
):
    user = await user_service.change_password(
        db=db,
        user_id=current_user.id,
        old_password=data.old_password,
        new_password=data.new_password,
    )
    return UserResponse.from_user(user)


@router.get("/feature-flags")
async def get_feature_flags_public(_current_user: CurrentUser):
    """Current feature toggles for UI (nav, guards). Same in-memory map as superadmin."""
    return feature_flags.all_flags()
