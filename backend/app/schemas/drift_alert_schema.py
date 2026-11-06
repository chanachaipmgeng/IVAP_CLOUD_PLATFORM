"""Pydantic schemas for ``model_drift_alerts``."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class DriftAlertResponse(BaseModel):
    id: UUID
    company_id: UUID
    pipeline_id: UUID | None = None
    camera_id: UUID | None = None
    ai_model_id: UUID | None = None
    alert_type: str
    metric: str | None = None
    baseline_value: float | None = None
    current_value: float | None = None
    kl_divergence: float | None = None
    severity: str
    status: str
    acknowledged_by: UUID | None = None
    acknowledged_at: datetime | None = None
    detail: dict[str, Any] | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class DriftAlertListResponse(BaseModel):
    items: list[DriftAlertResponse]
    total: int
