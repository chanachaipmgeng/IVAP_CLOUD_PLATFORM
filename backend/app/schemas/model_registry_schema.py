"""Pydantic schemas for the model-registry API (extends ``ai_model_versions``)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class ModelRegistryRegisterRequest(BaseModel):
    """Register a weight artefact into ``ai_model_versions`` (+ parent ``ai_models``)."""

    name: str = Field(min_length=1, max_length=255)
    version: str = Field(min_length=1, max_length=80)
    storage_uri: str | None = Field(
        default=None,
        max_length=1024,
        description="Canonical URI: file://... or s3://bucket/key. Optional when file_path is set.",
    )
    file_path: str | None = Field(
        default=None,
        max_length=500,
        description="Runtime path the worker/API already understand (e.g. /app/models_store/x.pt).",
    )
    sha256: str | None = Field(default=None, min_length=64, max_length=64)
    class_list: list[str] | None = None
    metrics: dict[str, Any] | None = Field(
        default=None,
        description="Evaluation metrics JSON (e.g. map50, map50_95, precision).",
    )
    dataset_version_id: UUID | None = None
    model_type: str = Field(default="yolov8", max_length=50)
    algorithm_code: str | None = Field(default=None, max_length=100)
    source: str = Field(default="registry", max_length=20)
    activate: bool = Field(
        default=False,
        description="When true, mark this version current and update AIModel.file_path.",
    )
    ai_model_id: UUID | None = Field(
        default=None,
        description="Attach to an existing AIModel; otherwise find-or-create by name.",
    )

    @field_validator("sha256")
    @classmethod
    def _hex_sha(cls, v: str | None) -> str | None:
        if v is None:
            return v
        lowered = v.strip().lower()
        if len(lowered) != 64 or any(c not in "0123456789abcdef" for c in lowered):
            raise ValueError("sha256 must be a 64-char lowercase hex digest")
        return lowered

    @field_validator("storage_uri")
    @classmethod
    def _uri_scheme(cls, v: str | None) -> str | None:
        if v is None:
            return v
        s = v.strip()
        if not (s.startswith("file://") or s.startswith("s3://")):
            raise ValueError("storage_uri must start with file:// or s3://")
        return s


class ModelRegistryEntry(BaseModel):
    id: UUID
    ai_model_id: UUID
    name: str
    version: str | None
    storage_uri: str | None
    file_path: str
    sha256: str | None
    file_size_bytes: int | None = None
    class_list: list[str] | None = None
    metrics: dict[str, Any] | None = None
    dataset_version_id: UUID | None = None
    source: str
    is_current: bool
    created_by: UUID | None = None
    created_at: datetime | None = None
    model_type: str | None = None

    model_config = {"from_attributes": True}


class ModelRegistryListResponse(BaseModel):
    items: list[ModelRegistryEntry]
    total: int
