from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class NotificationSettingsUpdate(BaseModel):
    line_notify_token: str | None = None
    webhook_url: str | None = None
    notification_enabled: bool | None = None
    notification_channels: dict[str, Any] | None = None


class AIDefaultConfigUpdate(BaseModel):
    ai_default_config: dict[str, Any] | None = None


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
    idle_warning_lead_minutes: int = Field(description="Minutes before timeout to show warning")
    access_token_expire_minutes: int = Field(description="JWT access token lifetime (platform)")
    refresh_token_enabled: bool = Field(description="Whether refresh tokens are issued")


class CompanySettingResponse(BaseModel):
    id: UUID
    company_id: UUID
    line_notify_token: str | None
    webhook_url: str | None
    notification_enabled: bool
    notification_channels: dict[str, Any] | None
    ai_default_config: dict[str, Any] | None
    session_policy: dict[str, Any] | None = None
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
