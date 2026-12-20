"""Pydantic schemas for enterprise P3–P5 governance APIs."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class StreamCredentialUpsert(BaseModel):
    username: str | None = Field(default=None, max_length=255)
    password: str | None = Field(default=None, max_length=512)


class StreamCredentialStatusResponse(BaseModel):
    configured: bool
    username_hint: str | None = None
    rotated_at: datetime | None = None


class SavedViewCreate(BaseModel):
    page_key: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=100)
    filters: dict[str, Any] = Field(default_factory=dict)
    is_shared: bool = False


class SavedViewResponse(BaseModel):
    id: UUID
    company_id: UUID
    user_id: UUID
    page_key: str
    name: str
    filters: dict[str, Any]
    is_shared: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DataExportJobCreate(BaseModel):
    export_type: str = Field(
        min_length=1,
        max_length=50,
        description="events | users | gdpr_full | pdpa_full",
    )
    filter: dict[str, Any] | None = None


class UsageQuotaLimits(BaseModel):
    camera_hours_month: int | None = Field(default=None, ge=1)
    events_month: int | None = Field(default=None, ge=1)
    inference_month: int | None = Field(default=None, ge=1)


class UsageQuotasUpdate(BaseModel):
    soft: UsageQuotaLimits | None = None
    hard: UsageQuotaLimits | None = None


class UsageDailyRow(BaseModel):
    usage_date: str
    camera_hours: float
    inference_count: int
    event_count: int

    model_config = {"from_attributes": True}


class UsageMeteringResponse(BaseModel):
    company_id: UUID
    plan_tier: str | None = None
    period_start: str | None = None
    period_end: str | None = None
    month_totals: dict[str, float]
    soft_limits: dict[str, int]
    hard_limits: dict[str, int]
    soft_exceeded: list[str]
    hard_exceeded: list[str]
    allowed: bool
    daily: list[UsageDailyRow]


class QuotaDashboardMetric(BaseModel):
    metric: str
    used: float
    soft_limit: int | None = None
    hard_limit: int | None = None
    soft_exceeded: bool = False
    hard_exceeded: bool = False


class QuotaDashboardResponse(BaseModel):
    company_id: UUID
    plan_tier: str | None = None
    allowed: bool
    soft_exceeded: list[str]
    hard_exceeded: list[str]
    period_start: str | None = None
    period_end: str | None = None
    metrics: list[QuotaDashboardMetric]
    usage: dict[str, float]
    soft_limits: dict[str, int]
    hard_limits: dict[str, int]


class ErasureRequestCreate(BaseModel):
    scope: str = Field(default="user", description="user | company")
    subject_user_id: UUID | None = None
    reason: str | None = Field(default=None, max_length=2000)


class ErasureRequestResponse(BaseModel):
    id: UUID
    company_id: UUID
    requested_by_user_id: UUID | None
    subject_user_id: UUID | None
    scope: str
    status: str
    reason: str | None
    approved_by_user_id: UUID | None
    approved_at: datetime | None
    executed_at: datetime | None
    evidence: dict[str, Any] | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DataExportJobResponse(BaseModel):
    id: UUID
    company_id: UUID
    requested_by_user_id: UUID | None
    export_type: str
    status: str
    filter: dict[str, Any] | None = Field(default=None, validation_alias="filter")
    file_path: str | None
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class WorkerNodeResponse(BaseModel):
    id: UUID
    worker_id: str
    hostname: str | None
    worker_type: str
    last_seen_at: datetime | None
    metadata: dict[str, Any] | None = Field(default=None, validation_alias="metadata_")
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class NotificationDeliveryResponse(BaseModel):
    id: UUID
    company_id: UUID
    event_id: UUID | None
    channel: str
    status: str
    latency_ms: float | None
    error_detail: str | None
    detail: dict[str, Any] | None
    created_at: datetime

    model_config = {"from_attributes": True}


class IntegrationTemplateResponse(BaseModel):
    code: str
    name: str
    description: str
    event_filter: dict[str, Any]
    payload_mode: str
    mapping_profile: dict[str, Any]


class IntegrationEndpointCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    endpoint_url: str = Field(min_length=1, max_length=2000)
    enabled: bool = True
    auth_type: str = Field(default="none", description="none|bearer|basic|hmac")
    auth_config: dict[str, Any] | None = None
    custom_headers: dict[str, Any] | None = None
    event_filter: dict[str, Any] | None = None
    mapping_profile: dict[str, Any] | None = None
    payload_mode: str = Field(default="canonical_v1", max_length=40)
    timeout_seconds: int = Field(default=10, ge=1, le=120)
    max_attempts: int = Field(default=5, ge=1, le=20)
    backoff_seconds: int = Field(default=2, ge=1, le=300)
    rate_limit_rps: int | None = Field(default=None, ge=1, le=1000)
    contract_version: str = Field(default="1", max_length=20)
    batch_enabled: bool = False
    batch_max_events: int = Field(default=10, ge=1, le=100)
    batch_flush_seconds: int = Field(default=5, ge=1, le=300)
    transport_type: str = Field(default="http_webhook", max_length=30)
    transport_config: dict[str, Any] | None = None
    media_delivery_mode: str = Field(default="url", max_length=30)


class IntegrationEndpointUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    endpoint_url: str | None = Field(default=None, min_length=1, max_length=2000)
    enabled: bool | None = None
    auth_type: str | None = Field(default=None, description="none|bearer|basic|hmac")
    auth_config: dict[str, Any] | None = None
    custom_headers: dict[str, Any] | None = None
    event_filter: dict[str, Any] | None = None
    mapping_profile: dict[str, Any] | None = None
    payload_mode: str | None = Field(default=None, max_length=40)
    timeout_seconds: int | None = Field(default=None, ge=1, le=120)
    max_attempts: int | None = Field(default=None, ge=1, le=20)
    backoff_seconds: int | None = Field(default=None, ge=1, le=300)
    rate_limit_rps: int | None = Field(default=None, ge=1, le=1000)
    contract_version: str | None = Field(default=None, max_length=20)
    batch_enabled: bool | None = None
    batch_max_events: int | None = Field(default=None, ge=1, le=100)
    batch_flush_seconds: int | None = Field(default=None, ge=1, le=300)
    transport_type: str | None = Field(default=None, max_length=30)
    transport_config: dict[str, Any] | None = None
    media_delivery_mode: str | None = Field(default=None, max_length=30)


class IntegrationEndpointResponse(BaseModel):
    id: UUID
    company_id: UUID
    name: str
    enabled: bool
    endpoint_url: str
    auth_type: str
    auth_config: dict[str, Any] | None
    custom_headers: dict[str, Any] | None
    event_filter: dict[str, Any] | None
    mapping_profile: dict[str, Any] | None
    payload_mode: str
    timeout_seconds: int
    max_attempts: int
    backoff_seconds: int
    rate_limit_rps: int | None
    contract_version: str
    batch_enabled: bool
    batch_max_events: int
    batch_flush_seconds: int
    transport_type: str
    transport_config: dict[str, Any] | None
    media_delivery_mode: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class IntegrationDeliveryResponse(BaseModel):
    id: UUID
    company_id: UUID
    integration_endpoint_id: UUID
    event_id: UUID
    status: str
    attempt_count: int
    next_retry_at: datetime | None
    latency_ms: float | None
    response_status: int | None
    response_body_snippet: str | None
    error_detail: str | None
    payload_preview: dict[str, Any] | None
    idempotency_key: str | None
    sent_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class IntegrationPreviewRequest(BaseModel):
    event_id: UUID | None = None


class IntegrationPreviewResponse(BaseModel):
    event_id: UUID
    canonical_payload: dict[str, Any]
    outbound_payload: dict[str, Any]


class IntegrationSendTestResponse(BaseModel):
    success: bool
    status_code: int | None
    latency_ms: float
    detail: str | None = None
    event_id: UUID


class IntegrationBulkRetryResponse(BaseModel):
    retried_count: int
    considered_count: int


class SsoProviderCreate(BaseModel):
    provider_type: str = Field(pattern=r"^(oidc|saml)$")
    name: str = Field(min_length=1, max_length=100)
    config: dict[str, Any] = Field(default_factory=dict)
    is_active: bool = False


class SsoProviderUpdate(BaseModel):
    provider_type: str | None = Field(default=None, pattern=r"^(oidc|saml)$")
    name: str | None = Field(default=None, min_length=1, max_length=100)
    config: dict[str, Any] | None = None
    is_active: bool | None = None


class SsoProviderResponse(BaseModel):
    id: UUID
    company_id: UUID
    provider_type: str
    name: str
    config: dict[str, Any]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SsoDiscoverResponse(BaseModel):
    id: UUID
    name: str
    provider_type: str


class RbacMeResponse(BaseModel):
    """Effective roles + permissions for the authenticated user."""

    roles: list[str] = Field(
        description="Role codes from user_role_assignments (or legacy)"
    )
    permissions: list[str] = Field(
        description="Merged permission strings for this user"
    )
    rbac_strict: bool = Field(description="True when ENABLE_RBAC_AUTH is on")


class TenantRoleResponse(BaseModel):
    id: UUID
    code: str
    name: str
    is_system: bool
    permissions: list[str]
    description: str | None = None


class PermissionCatalogResponse(BaseModel):
    permissions: list[str] = Field(
        description="Assignable permission strings for custom roles"
    )


class TenantRoleCreate(BaseModel):
    code: str = Field(
        min_length=2,
        max_length=50,
        pattern=r"^[a-z][a-z0-9_]*$",
        description="Unique role code (lowercase snake_case)",
    )
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    permissions: list[str] = Field(min_length=1)


class TenantRoleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    permissions: list[str] | None = Field(default=None, min_length=1)


class UserRoleAssignmentUpdate(BaseModel):
    role_id: UUID = Field(
        description="Tenant role to assign (replaces current assignments)"
    )


class UserRoleAssignmentResponse(BaseModel):
    user_id: UUID
    role_id: UUID
    role_code: str
