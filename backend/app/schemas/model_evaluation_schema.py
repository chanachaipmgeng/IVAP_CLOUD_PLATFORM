"""Pydantic schemas for ``model_evaluations``.

Phase 1.2 — เก็บ per-class metrics + confusion matrix นอกเหนือจาก scalar mAP เดิม.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class EvaluationCreate(BaseModel):
    """Body for ``POST /ai-models/{id}/evaluate``."""

    dataset_id: UUID
    dataset_version_id: UUID | None = None
    split: str = Field(default="val", description="train | val | test | golden")
    notes: str | None = None


class PerClassMetric(BaseModel):
    AP50: float | None = None
    AP50_95: float | None = None
    precision: float | None = None
    recall: float | None = None
    support: int | None = None


class EvaluationResponse(BaseModel):
    id: UUID
    company_id: UUID
    ai_model_id: UUID
    training_job_id: UUID | None = None
    dataset_id: UUID | None = None
    dataset_version_id: UUID | None = None
    split: str
    status: str
    metrics: dict[str, Any] | None = None
    per_class: dict[str, PerClassMetric] | None = None
    confusion_matrix: list[list[int]] | dict[str, Any] | None = None
    class_names: list[str] | None = None
    artifact_dir: str | None = None
    notes: str | None = None
    error_message: str | None = None
    evaluator_user_id: UUID | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class EvaluationListResponse(BaseModel):
    items: list[EvaluationResponse]
    total: int
