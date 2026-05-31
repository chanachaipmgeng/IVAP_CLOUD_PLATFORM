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
        description="events | users | gdpr_full",
    )
    filter: dict[str, Any] | None = None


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


class SsoProviderCreate(BaseModel):
    provider_type: str = Field(pattern=r"^(oidc|saml)$")
    name: str = Field(min_length=1, max_length=100)
    config: dict[str, Any] = Field(default_factory=dict)
    is_active: bool = False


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

    roles: list[str] = Field(description="Role codes from user_role_assignments (or legacy)")
    permissions: list[str] = Field(description="Merged permission strings for this user")
    rbac_strict: bool = Field(description="True when ENABLE_RBAC_AUTH is on")


class TenantRoleResponse(BaseModel):
    id: UUID
    code: str
    name: str
    is_system: bool
    permissions: list[str]
    description: str | None = None


class PermissionCatalogResponse(BaseModel):
    permissions: list[str] = Field(description="Assignable permission strings for custom roles")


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
    role_id: UUID = Field(description="Tenant role to assign (replaces current assignments)")


class UserRoleAssignmentResponse(BaseModel):
    user_id: UUID
    role_id: UUID
    role_code: str
