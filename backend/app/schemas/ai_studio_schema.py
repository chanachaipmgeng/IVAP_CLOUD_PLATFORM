from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.model_evaluation_schema import EvaluationResponse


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
    updated_at: datetime | None = Field(
        default=None,
        description="Last metadata change (upload, ZIP import, etc.).",
    )
    training_jobs_count: int = Field(
        default=0,
        description="Total training jobs ever started on this dataset.",
    )
    active_training_jobs_count: int = Field(
        default=0,
        description="Jobs queued or running.",
    )
    completed_training_jobs_count: int = Field(
        default=0,
        description="Jobs that finished successfully.",
    )
    versions_count: int = Field(
        default=0,
        description="Immutable dataset snapshots (Phase 3.6).",
    )
    latest_version_label: str | None = Field(
        default=None,
        description="Most recent snapshot label, if any.",
    )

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
    version_id: UUID | None = None
    version_label: str | None = None


class DatasetVersionResponse(BaseModel):
    """Phase 3.6 — immutable snapshot record exposed via the API."""

    id: UUID
    dataset_id: UUID
    version_label: str
    storage_path: str
    image_count: int
    manifest: dict[str, Any] | None
    parent_version_id: UUID | None
    created_by: UUID | None
    created_at: datetime

    class Config:
        from_attributes = True


class DatasetClassesResponse(BaseModel):
    names: list[str] = Field(default_factory=list)


class DatasetClassesUpdate(BaseModel):
    names: list[str] = Field(min_length=1, max_length=200)


class DatasetVersionCreate(BaseModel):
    source: str = "manual"


class TrainingJobCreate(BaseModel):
    dataset_id: UUID
    dataset_version_id: UUID | None = None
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
    dataset_id: UUID | None = Field(
        default=None,
        description="Null after the source dataset was deleted; use dataset_name.",
    )
    dataset_name: str | None = Field(
        default=None,
        description="Human-readable dataset name (snapshot survives dataset delete).",
    )
    dataset_removed: bool = Field(
        default=False,
        description="True when dataset_id is null but a name snapshot exists.",
    )
    dataset_version_id: UUID | None = Field(
        default=None,
        description="Immutable dataset snapshot used for this job (Phase 3.6).",
    )
    dataset_version_label: str | None = Field(
        default=None,
        description="Label of the pinned dataset version, e.g. v_20250101T120000.",
    )
    class_list: list[str] | None = Field(
        default=None,
        description="Class names frozen on the training job config.",
    )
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
    resume_available: bool = Field(
        default=False,
        description="True when status is failed and ``_train_runs/<job_id>/weights/last.pt`` exists on MODELS_DIR.",
    )

    model_config = {"from_attributes": True}


class TrainingResultsSeries(BaseModel):
    name: str
    key: str
    values: list[float | None]


class TrainingResultsCurveResponse(BaseModel):
    epochs: list[int]
    series: list[TrainingResultsSeries]


class TrainingRunArtifactItem(BaseModel):
    name: str
    kind: str = Field(description="image | data | other")


class TrainingRunArtifactsResponse(BaseModel):
    job_id: UUID
    dataset_id: UUID | None = None
    dataset_name: str
    dataset_removed: bool = False
    dataset_version_id: UUID | None = None
    dataset_version_label: str | None = None
    curve: TrainingResultsCurveResponse | None = None
    artifacts: list[TrainingRunArtifactItem] = Field(default_factory=list)


class PlaygroundRequest(BaseModel):
    algorithm_code: str = "yolov8"
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)


class PlaygroundModelUsed(BaseModel):
    ai_model_id: UUID | None = None
    name: str
    file_path: str | None = None
    model_type: str | None = None
    version: str | None = None
    is_default: bool = False


class PlaygroundInputMeta(BaseModel):
    width: int | None = None
    height: int | None = None
    source_kind: str = Field(
        description="image | video_first_frame | webcam | camera",
    )
    file_size_bytes: int | None = None
    original_filename: str | None = None
    video_frame_count: int | None = Field(
        default=None,
        description="Total frames reported by container (video only)",
    )
    video_duration_sec: float | None = None
    video_frames_used: int | None = Field(
        default=None,
        description="Frames sent to the model (playground video uses 1)",
    )


class PlaygroundMetricsPreview(BaseModel):
    evaluation_id: UUID | None = None
    mAP50: float | None = None
    mAP50_95: float | None = None
    precision: float | None = None
    recall: float | None = None
    completed_at: datetime | None = None


class PlaygroundResult(BaseModel):
    detections: list[dict[str, Any]]
    annotated_image_url: str | None = None
    processing_time_ms: float
    demo_mode: bool = False
    demo_message: str | None = None
    job_id: str | None = None
    queue_wait_ms: float | None = None
    model_used: PlaygroundModelUsed | None = None
    input_meta: PlaygroundInputMeta | None = None
    metrics_preview: PlaygroundMetricsPreview | None = None


class PlaygroundStatusResponse(BaseModel):
    playground_queue_length: int = 0
    inference_workers_online: int = 0
    active_playground_jobs: int = 0
    task_queue_length: int = 0


class PlaygroundHistoryItem(BaseModel):
    job_id: str
    created_at: datetime
    algorithm_code: str
    source_kind: str
    detection_count: int = 0
    processing_time_ms: float = 0.0
    queue_wait_ms: float | None = None
    model_name: str | None = None
    demo_mode: bool = False


class PlaygroundHistoryResponse(BaseModel):
    items: list[PlaygroundHistoryItem] = Field(default_factory=list)


class PlaygroundModelPreviewResponse(BaseModel):
    model_used: PlaygroundModelUsed
    metrics_preview: PlaygroundMetricsPreview | None = None


# ── Phase 2.1: Annotation editor ───────────────────────────────────────────


class BBoxAnnotation(BaseModel):
    """Single bbox annotation — bbox is normalized (0-1) ``[x, y, w, h]``."""

    class_id: int = Field(ge=0)
    class_name: str | None = None
    bbox: list[float] = Field(min_length=4, max_length=4)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class AnnotationUpdateRequest(BaseModel):
    annotations: list[BBoxAnnotation] = Field(default_factory=list)
    width: int | None = Field(default=None, ge=1)
    height: int | None = Field(default=None, ge=1)


class AnnotationResponse(BaseModel):
    id: UUID
    dataset_id: UUID
    file_path: str
    annotations: dict[str, Any] | None = None
    width: int | None = None
    height: int | None = None

    model_config = {"from_attributes": True}


# ── Phase 2.7: Dataset health insights ─────────────────────────────────────


class DatasetClassCount(BaseModel):
    class_name: str
    count: int


class DatasetStatsResponse(BaseModel):
    total_images: int
    labeled_images: int
    unlabeled_images: int
    class_distribution: list[DatasetClassCount]
    train_count: int
    val_count: int
    test_count: int
    warnings: list[str]


# ── Phase 3.8: Auto-label ──────────────────────────────────────────────────


class AutoLabelRequest(BaseModel):
    ai_model_id: UUID
    confidence_threshold: float = Field(default=0.35, ge=0.0, le=1.0)


class AutoLabelJobResponse(BaseModel):
    job_id: str
    status: str
    queued: int


# ── Phase 2.2: Promote training job → AIModel ─────────────────────────────


class PromoteTrainingJobRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    algorithm_code: str = Field(min_length=1, max_length=100)
    model_type: str | None = Field(default=None, max_length=50)
    version: str | None = Field(default=None, max_length=64)
    set_active: bool = True


# ── Phase 2.6: Save-to-dataset (Playground / Events / Playback) ──────────


class SaveToDatasetRequest(BaseModel):
    """Copy a file (snapshot / playground output / clip frame) into a dataset."""

    source_path: str = Field(min_length=1, max_length=2048)
    label: str | None = Field(default=None, max_length=200)
    suggested_annotations: list[BBoxAnnotation] | None = None


class SaveToDatasetResponse(BaseModel):
    dataset_id: UUID
    image_id: UUID
    file_path: str


# ── Model compare (latest completed tenant evaluations) ───────────────────


class ModelCompareSide(BaseModel):
    id: UUID
    name: str
    version: str | None = None
    model_type: str | None = None
    class_list: list[str] | None = None
    evaluation: EvaluationResponse | None = None


class ModelCompareResponse(BaseModel):
    left: ModelCompareSide
    right: ModelCompareSide
