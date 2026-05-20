from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class EventCreate(BaseModel):
    pipeline_id: UUID
    company_id: UUID
    camera_id: UUID | None = None
    event_type: str = Field(min_length=1, max_length=50)
    payload: dict[str, Any] | None = None
    snapshot_url: str | None = None
    clip_url: str | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class EventHandleRequest(BaseModel):
    status: str = Field(pattern=r"^(handled|dismissed)$")


class BulkHandleRequest(BaseModel):
    """Request body สำหรับ bulk handle events."""
    event_ids: list[UUID] = Field(min_length=1, max_length=500)
    status: str = Field(pattern=r"^(handled|dismissed)$")


class BulkHandleResponse(BaseModel):
    updated: int
    status: str


class BulkDeleteEventsRequest(BaseModel):
    """Delete events and optional on-disk snapshot/clip media."""

    event_ids: list[UUID] | None = Field(
        default=None,
        max_length=500,
        description="Explicit event UUIDs to delete (max 500).",
    )
    pipeline_id: UUID | None = None
    camera_id: UUID | None = None
    event_type: str | None = None
    status: str | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    q: str | None = None
    delete_media: bool = Field(
        default=True,
        description="Remove snapshot JPEG and event clip files from disk when URLs are under /snapshots/ and /clips/.",
    )


class BulkDeleteEventsResponse(BaseModel):
    deleted: int = Field(ge=0)
    media_files_removed: int = Field(ge=0)



class EventResponse(BaseModel):
    id: UUID
    pipeline_id: UUID
    camera_id: UUID | None = None
    company_id: UUID
    event_type: str
    payload: dict[str, Any] | None
    snapshot_url: str | None
    clip_url: str | None
    confidence: float | None
    status: str
    handled_by: UUID | None
    handled_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class EventFilter(BaseModel):
    pipeline_id: UUID | None = None
    event_type: str | None = None
    status: str | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None


class EventListResponse(BaseModel):
    items: list[EventResponse]
    total: int
