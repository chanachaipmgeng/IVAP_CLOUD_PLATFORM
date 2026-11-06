"""SCIM 2.0 User subset schemas (RFC 7643/7644 — create/update/deactivate)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

SCIM_USER_SCHEMA = "urn:ietf:params:scim:schemas:core:2.0:User"
SCIM_LIST_SCHEMA = "urn:ietf:params:scim:api:messages:2.0:ListResponse"
SCIM_ERROR_SCHEMA = "urn:ietf:params:scim:api:messages:2.0:Error"
SCIM_PATCH_SCHEMA = "urn:ietf:params:scim:api:messages:2.0:PatchOp"


class ScimName(BaseModel):
    formatted: str | None = None
    givenName: str | None = None
    familyName: str | None = None


class ScimEmail(BaseModel):
    value: EmailStr
    primary: bool = True
    type: str | None = "work"


class ScimUserCreate(BaseModel):
    schemas: list[str] = Field(default_factory=lambda: [SCIM_USER_SCHEMA])
    userName: EmailStr
    displayName: str | None = None
    name: ScimName | None = None
    emails: list[ScimEmail] | None = None
    active: bool = True
    # IVAP extension: map to tenant role (user | company_admin)
    roles: list[dict[str, Any]] | None = None


class ScimUserReplace(BaseModel):
    schemas: list[str] = Field(default_factory=lambda: [SCIM_USER_SCHEMA])
    userName: EmailStr | None = None
    displayName: str | None = None
    name: ScimName | None = None
    emails: list[ScimEmail] | None = None
    active: bool | None = None
    roles: list[dict[str, Any]] | None = None


class ScimPatchOp(BaseModel):
    op: str
    path: str | None = None
    value: Any = None


class ScimPatchRequest(BaseModel):
    schemas: list[str] = Field(default_factory=lambda: [SCIM_PATCH_SCHEMA])
    Operations: list[ScimPatchOp]


class ScimMeta(BaseModel):
    resourceType: str = "User"
    created: str | None = None
    lastModified: str | None = None
    location: str | None = None


class ScimUserResource(BaseModel):
    schemas: list[str] = Field(default_factory=lambda: [SCIM_USER_SCHEMA])
    id: UUID
    userName: str
    displayName: str
    active: bool
    emails: list[ScimEmail] = Field(default_factory=list)
    meta: ScimMeta | None = None
    roles: list[dict[str, str]] = Field(default_factory=list)


class ScimListResponse(BaseModel):
    schemas: list[str] = Field(default_factory=lambda: [SCIM_LIST_SCHEMA])
    totalResults: int
    startIndex: int = 1
    itemsPerPage: int
    Resources: list[ScimUserResource]
