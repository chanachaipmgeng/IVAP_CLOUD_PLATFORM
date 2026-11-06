from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.password_policy import validate_new_password

if TYPE_CHECKING:
    from app.models.user import User

_MISSING_FACE_CACHE = object()

# ── Token ──


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 — OAuth2 token-type label, not a secret
    refresh_token: str | None = None
    #: Policy requires TOTP for this user but none is enrolled — the token only
    #: opens the enrollment endpoints until they finish (see mfa_policy_service).
    mfa_setup_required: bool = False


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class LogoutRequest(BaseModel):
    """Optional body for POST /auth/logout — include the refresh token so it
    gets revoked together with the access token."""

    refresh_token: str | None = None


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
    #: TOTP code — required (via 401) when the account has MFA enabled.
    otp_code: str | None = Field(default=None, min_length=6, max_length=8)


class MfaSetupResponse(BaseModel):
    secret: str
    otpauth_url: str
    #: Inline `<svg>` of the otpauth URL, ready to drop into the page. Rendered
    #: server-side so no client needs a QR library and no asset route is exposed
    #: (the URL contains the shared secret — it must not become a cacheable GET).
    qr_svg: str = ""


class MfaCodeRequest(BaseModel):
    code: str = Field(min_length=6, max_length=8)


class UserEmployeeProfile(BaseModel):
    """Optional HR fields stored in ``users.ui_preferences.employee_profile``."""

    phone: str | None = Field(default=None, max_length=32)
    employee_id: str | None = Field(default=None, max_length=64)
    department: str | None = Field(default=None, max_length=128)
    job_title: str | None = Field(default=None, max_length=128)
    notes: str | None = Field(default=None, max_length=2000)


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)
    role: str = Field(default="user", pattern=r"^(superadmin|company_admin|user)$")
    company_id: UUID | None = None
    employee_profile: UserEmployeeProfile | None = None

    _password_policy = field_validator("password")(validate_new_password)


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(min_length=8, max_length=128)

    _password_policy = field_validator("new_password")(validate_new_password)


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    role: str | None = Field(default=None, pattern=r"^(superadmin|company_admin|user)$")
    is_active: bool | None = None
    employee_profile: UserEmployeeProfile | None = None


class UserSelfUpdate(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)
    employee_profile: UserEmployeeProfile | None = None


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
    mfa_enabled: bool = False
    has_face_enrolled: bool = False
    avatar_url: str | None = None
    phone: str | None = None
    employee_id: str | None = None
    department: str | None = None
    job_title: str | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

    @staticmethod
    def _profile_from_prefs(prefs: dict[str, Any] | None) -> dict[str, str | None]:
        prefs = prefs or {}
        ep = prefs.get("employee_profile") or {}
        if not isinstance(ep, dict):
            ep = {}
        return {
            "avatar_url": prefs.get("avatar_url"),
            "phone": ep.get("phone"),
            "employee_id": ep.get("employee_id"),
            "department": ep.get("department"),
            "job_title": ep.get("job_title"),
            "notes": ep.get("notes"),
        }

    @classmethod
    def from_user(
        cls,
        user: "User",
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
        profile = cls._profile_from_prefs(getattr(user, "ui_preferences", None))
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
            mfa_enabled=bool(getattr(user, "mfa_enabled", False)),
            has_face_enrolled=has_face,
            avatar_url=profile["avatar_url"],
            phone=profile["phone"],
            employee_id=profile["employee_id"],
            department=profile["department"],
            job_title=profile["job_title"],
            notes=profile["notes"],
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
