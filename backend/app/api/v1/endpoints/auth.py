from fastapi import APIRouter, Depends, Request

from app.core.dependencies import CurrentUser, DBSession, require_role
from app.services.feature_flags import feature_flags
from app.core.limiter import limiter
from app.models.user import User
from app.schemas.user_schema import Token, UserCreate, UserLogin, UserResponse
from app.services import user_service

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


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: CurrentUser):
    return UserResponse.from_user(current_user)


@router.get("/feature-flags")
async def get_feature_flags_public(_current_user: CurrentUser):
    """Current feature toggles for UI (nav, guards). Same in-memory map as superadmin."""
    return feature_flags.all_flags()
