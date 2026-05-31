"""Pydantic schemas for audit log API responses."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AuditLogResponse(BaseModel):
    id: UUID
    company_id: UUID | None
    user_id: UUID | None
    action: str
    resource_type: str
    resource_id: str | None
    detail: dict[str, Any] | None
    ip_address: str | None
    user_agent: str | None
    request_id: str | None = None
    before_state: dict[str, Any] | None = None
    after_state: dict[str, Any] | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AuditLogListResponse(BaseModel):
    items: list[AuditLogResponse]
    total: int
