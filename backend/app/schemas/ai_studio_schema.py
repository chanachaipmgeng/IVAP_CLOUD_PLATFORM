from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class DatasetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    category: str | None = None


class DatasetResponse(BaseModel):
    id: UUID
    company_id: UUID
    name: str
    description: str | None
    category: str | None
    image_count: int
    storage_path: str | None
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DatasetImageResponse(BaseModel):
    id: UUID
    dataset_id: UUID
    file_path: str
    label: str | None
    annotations: dict[str, Any] | None
    width: int | None
    height: int | None
    created_at: datetime

    model_config = {"from_attributes": True}


class DatasetDetailResponse(DatasetResponse):
    images: list[DatasetImageResponse] = []


class DatasetZipUploadResponse(BaseModel):
    """YOLO / Roboflow-style dataset archive extracted to dataset storage."""

    extracted_files: int = Field(ge=0)
    image_count: int = Field(ge=0)


class TrainingJobCreate(BaseModel):
    dataset_id: UUID
    base_model: str = "yolov8n.pt"
    # epochs, batch_size, imgsz — พื้นฐาน; ตัวเลือกเพิ่ม: device (override WORKER_DEVICE),
    # workers, patience, warmup_epochs, lr0, optimizer, cache, rect, cos_lr, amp, seed, … (ดู sanitize_train_extras ใน worker)
    config: dict[str, Any] | None = Field(
        default_factory=lambda: {
            "epochs": 50,
            "batch_size": 16,
            "imgsz": 640,
        }
    )


class TrainingJobResponse(BaseModel):
    id: UUID
    company_id: UUID
    dataset_id: UUID
    base_model: str
    config: dict[str, Any] | None
    status: str
    progress: int
    result_model_path: str | None
    metrics: dict[str, Any] | None
    started_at: datetime | None
    completed_at: datetime | None
    error_message: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class PlaygroundRequest(BaseModel):
    algorithm_code: str = "yolov8"
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)


class PlaygroundResult(BaseModel):
    detections: list[dict[str, Any]]
    annotated_image_url: str | None = None
    processing_time_ms: float
    demo_mode: bool = False
    demo_message: str | None = None
