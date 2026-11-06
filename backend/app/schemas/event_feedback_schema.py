"""Pydantic schemas for ``event_feedback``."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

Verdict = Literal[
    "true_positive",
    "false_positive",
    "true_negative",
    "false_negative",
    "needs_correction",
]


class FeedbackCreate(BaseModel):
    verdict: Verdict
    corrected_labels: list[dict[str, Any]] | None = Field(
        default=None,
        description="When verdict='needs_correction', list of {label, bbox: [x,y,w,h]}",
    )
    notes: str | None = None


class FeedbackResponse(BaseModel):
    id: UUID
    company_id: UUID
    event_id: UUID
    reviewer_user_id: UUID | None = None
    verdict: str
    corrected_labels: list[dict[str, Any]] | None = None
    notes: str | None = None
    sent_to_dataset_id: UUID | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class SendEventToDatasetRequest(BaseModel):
    dataset_id: UUID
    use_corrected_labels: bool = Field(
        default=True,
        description="If true, write YOLO .txt from event_feedback.corrected_labels;"
        " otherwise use the event payload detections.",
    )


class SendEventToDatasetResponse(BaseModel):
    dataset_image_id: UUID
    annotations_written: int
