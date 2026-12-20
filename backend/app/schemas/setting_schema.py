from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class NotificationSettingsUpdate(BaseModel):
    line_notify_token: str | None = None
    webhook_url: str | None = None
    notification_enabled: bool | None = None
    notification_channels: dict[str, Any] | None = None


class AIDefaultConfigUpdate(BaseModel):
    ai_default_config: dict[str, Any] | None = None


class SoundRegistryUpdate(BaseModel):
    """Tenant-wide event-sound registry update. Merge semantics for ``by_type``:
    a ``null`` value removes that event-type override (falls back to default).
    Sound ids are validated against built-ins + the tenant's custom sounds in the
    service layer (which has the registry context)."""

    default_sound: str | None = Field(
        default=None,
        max_length=64,
        description="Sound id used when an event type has no specific override",
    )
    by_type: dict[str, str | None] | None = Field(
        default=None,
        description="Map of event_type -> sound id; null value clears the override",
    )
    toast_seconds: int | None = Field(
        default=None,
        ge=3,
        le=30,
        description="Default detection-toast duration in seconds (3–30)",
    )
    toast_by_type: dict[str, int | None] | None = Field(
        default=None,
        description="Map of event_type -> toast seconds; null value clears the override",
    )

    @field_validator("toast_by_type")
    @classmethod
    def validate_toast_by_type(
        cls, value: dict[str, int | None] | None
    ) -> dict[str, int | None] | None:
        if value is None:
            return value
        for event_type, seconds in value.items():
            if seconds is None:
                continue
            if isinstance(seconds, bool) or not isinstance(seconds, int):
                raise ValueError(f"Toast seconds for {event_type} must be an integer")
            if seconds < 3 or seconds > 30:
                raise ValueError(
                    f"Toast seconds for {event_type} must be between 3 and 30"
                )
        return value


class CustomSound(BaseModel):
    id: str
    label: str
    url: str


class SoundRegistryResponse(BaseModel):
    default_sound: str = Field(description="Tenant default alert sound id")
    by_type: dict[str, str] = Field(
        default_factory=dict,
        description="Per-event-type sound overrides",
    )
    custom_sounds: list[CustomSound] = Field(
        default_factory=list,
        description="Tenant-uploaded custom sounds",
    )
    toast_seconds: int = Field(
        default=9,
        description="Default detection-toast duration in seconds",
    )
    toast_by_type: dict[str, int] = Field(
        default_factory=dict,
        description="Per-event-type toast duration overrides in seconds",
    )


class CustomSoundLabel(BaseModel):
    label: str | None = Field(default=None, max_length=80)


class SessionPolicyUpdate(BaseModel):
    idle_timeout_minutes: int | None = Field(
        default=None,
        ge=5,
        le=480,
        description="Minutes of inactivity before the UI logs the user out (tenant override)",
    )
    idle_warning_lead_minutes: int | None = Field(
        default=None,
        ge=1,
        le=60,
        description="Show idle warning this many minutes before timeout",
    )


class SessionPolicyResponse(BaseModel):
    idle_timeout_minutes: int = Field(description="Effective idle logout threshold")
    idle_warning_lead_minutes: int = Field(
        description="Minutes before timeout to show warning"
    )
    access_token_expire_minutes: int = Field(
        description="JWT access token lifetime (platform)"
    )
    refresh_token_enabled: bool = Field(description="Whether refresh tokens are issued")


class SecurityPolicyUpdate(BaseModel):
    """Tenant MFA enrollment requirements.

    Sending the list replaces it; sending ``null`` clears the tenant layer and
    falls back to the platform floor alone. The floor itself is not editable
    here — a tenant can only require MFA of *more* roles, never fewer."""

    mfa_required_roles: list[str] | None = Field(
        default=None,
        description="Role codes that must have TOTP enrolled (tenant addition to the platform floor)",
    )


class SecurityPolicyResponse(BaseModel):
    mfa_required_roles: list[str] = Field(
        description="Effective roles requiring TOTP (platform floor ∪ tenant policy)"
    )
    platform_required_roles: list[str] = Field(
        description="Deploy-level floor — shown disabled in the UI, cannot be unset by a tenant"
    )
    available_roles: list[str] = Field(description="Selectable role codes")


class RetentionPolicyUpdate(BaseModel):
    """Per-tenant data retention (days) — keys match
    ``company_quota_service.get_effective_retention_days``. Only fields sent are
    updated (merge); omit to leave a kind on the global default."""

    events_days: int | None = Field(default=None, ge=0, le=3650)
    recordings_days: int | None = Field(default=None, ge=0, le=3650)
    clips_days: int | None = Field(default=None, ge=0, le=3650)
    snapshots_days: int | None = Field(default=None, ge=0, le=3650)
    playground_days: int | None = Field(default=None, ge=0, le=3650)
    exports_days: int | None = Field(default=None, ge=0, le=3650)
    camera_streams_days: int | None = Field(default=None, ge=0, le=3650)
    floor_plans_days: int | None = Field(default=None, ge=0, le=3650)


class CompanySettingResponse(BaseModel):
    id: UUID
    company_id: UUID
    line_notify_token: str | None
    webhook_url: str | None
    notification_enabled: bool
    notification_channels: dict[str, Any] | None
    ai_default_config: dict[str, Any] | None
    session_policy: dict[str, Any] | None = None
    retention_policy: dict[str, Any] | None = None
    security_policy: dict[str, Any] | None = None
    sound_registry: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


NotificationTestChannel = Literal["line", "webhook", "email", "telegram", "discord"]


class TestNotificationRequest(BaseModel):
    channel: NotificationTestChannel = Field(
        ...,
        description="Which channel to send a one-off test message through",
    )


class TestNotificationResponse(BaseModel):
    success: bool
    channel: str
    latency_ms: float
    detail: str | None = None
