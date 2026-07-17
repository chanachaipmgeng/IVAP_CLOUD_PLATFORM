from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

_MISSING_FACE_CACHE = object()

# ── Token ──

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    refresh_token: str | None = None


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class TokenPayload(BaseModel):
    sub: str
    company_id: str | None = None
    role: str
    assigned_role_code: str | None = None
    permissions: list[str] = Field(default_factory=list)
    exp: int


# ── User ──

class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)
    role: str = Field(default="user", pattern=r"^(superadmin|company_admin|user)$")
    company_id: UUID | None = None

class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(min_length=8, max_length=128)

class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    role: str | None = Field(default=None, pattern=r"^(superadmin|company_admin|user)$")
    is_active: bool | None = None


class UserSelfUpdate(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)


class UserResponse(BaseModel):
    id: UUID
    email: str
    full_name: str
    role: str
    assigned_role_code: str | None = Field(
        default=None,
        description="Effective tenant RBAC role code (includes custom roles)",
    )
    assigned_role_name: str | None = Field(
        default=None,
        description="Display name of the assigned tenant role",
    )
    company_id: UUID | None
    plan_tier: str | None = None
    max_cameras: int | None = None
    is_active: bool
    has_face_enrolled: bool = False
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

    @classmethod
    def from_user(
        cls,
        user,
        *,
        assigned_role_code: str | None = None,
        assigned_role_name: str | None = None,
        plan_tier: str | None = None,
        max_cameras: int | None = None,
    ) -> "UserResponse":
        cached = getattr(user, "_ai_vision_cached_face_enrolled", _MISSING_FACE_CACHE)
        if cached is not _MISSING_FACE_CACHE:
            has_face = bool(cached)
        else:
            has_face = user.face_embedding is not None
        return cls(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            assigned_role_code=assigned_role_code,
            assigned_role_name=assigned_role_name,
            company_id=user.company_id,
            plan_tier=plan_tier,
            max_cameras=max_cameras,
            is_active=user.is_active,
            has_face_enrolled=has_face,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )


class UserListResponse(BaseModel):
    items: list[UserResponse]
    total: int


class PlatformUserResponse(UserResponse):
    """Superadmin list row: tenant company name when ``company_id`` is set."""

    company_name: str | None = None


class PlatformUserListResponse(BaseModel):
    items: list[PlatformUserResponse]
    total: int
