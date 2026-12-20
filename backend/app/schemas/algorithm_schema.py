from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class AlgorithmCreate(BaseModel):
    code: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9_]+$")
    name: str = Field(min_length=1, max_length=255)
    category: str = Field(min_length=1, max_length=50)
    description: str = ""
    model_type: str = Field(min_length=1, max_length=50)
    default_weights: str | None = None
    default_config: dict[str, Any] | None = None
    config_schema: dict[str, Any] | None = None
    supported_events: list[str] | None = None
    icon: str | None = None
    is_builtin: bool = True


class AlgorithmUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    description: str | None = None
    default_weights: str | None = None
    default_config: dict[str, Any] | None = None
    config_schema: dict[str, Any] | None = None
    supported_events: list[str] | None = None
    icon: str | None = None
    is_active: bool | None = None


class AlgorithmResponse(BaseModel):
    id: UUID
    code: str
    name: str
    category: str
    description: str
    model_type: str
    default_weights: str | None
    default_config: dict[str, Any] | None
    config_schema: dict[str, Any] | None = None
    supported_events: list[str] | None
    icon: str | None
    is_builtin: bool
    is_active: bool
    runtime_ready: bool = True
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AlgorithmCategoryResponse(BaseModel):
    category: str
    count: int
    algorithms: list[AlgorithmResponse]
