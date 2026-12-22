from datetime import datetime
from typing import Any, Literal, Self
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.utils.browser_feed import parse_browser_feed_id

_PROTOCOL_PATTERN = r"^(rtsp|rtmp|http|gb28181|file|browser)$"


# ── Company ──


class CompanyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    slug: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9\-]+$")
    description: str | None = None
    plan_tier: str = "ppe_starter"
    max_cameras: int | None = 1
    max_pipelines: int | None = None
    max_concurrent_running_pipelines: int | None = Field(default=None, ge=1, le=500)
    max_storage_bytes: int | None = Field(default=None, ge=0)
    default_timezone: str | None = Field(default=None, max_length=64)
    legal_name: str | None = Field(default=None, max_length=255)
    contact_email: EmailStr | None = None
    contact_phone: str | None = Field(default=None, max_length=64)
    locale: str | None = Field(default=None, pattern=r"^(th|en)$")


class CompanyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    is_active: bool | None = None
    plan_tier: str | None = Field(default=None, max_length=32)
    max_cameras: int | None = Field(default=None, ge=0)
    max_pipelines: int | None = Field(default=None, ge=0)
    max_concurrent_running_pipelines: int | None = Field(default=None, ge=1, le=500)
    max_storage_bytes: int | None = Field(default=None, ge=0)
    default_timezone: str | None = Field(default=None, max_length=64)
    legal_name: str | None = Field(default=None, max_length=255)
    contact_email: EmailStr | None = None
    contact_phone: str | None = Field(default=None, max_length=64)
    locale: str | None = Field(default=None, pattern=r"^(th|en)$")
    feature_overrides: dict[str, Any] | None = None


class CompanyProfileUpdate(BaseModel):
    """Tenant-editable company fields (Settings → Company profile)."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    legal_name: str | None = Field(default=None, max_length=255)
    contact_email: EmailStr | None = None
    contact_phone: str | None = Field(default=None, max_length=64)
    locale: str | None = Field(default=None, pattern=r"^(th|en)$")
    default_timezone: str | None = Field(default=None, max_length=64)


class CompanyResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    description: str | None
    is_active: bool
    plan_tier: str = "standard"
    max_cameras: int | None = None
    max_pipelines: int | None = None
    max_concurrent_running_pipelines: int = 10
    max_storage_bytes: int | None = None
    default_timezone: str = "Asia/Bangkok"
    logo_url: str | None = None
    legal_name: str | None = None
    contact_email: str | None = None
    contact_phone: str | None = None
    locale: str = "th"
    feature_overrides: dict[str, Any] | None = None
    usage_quotas: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CompanyProfileResponse(BaseModel):
    """Read-only tenant company profile for UI chrome and Settings."""

    id: UUID
    name: str
    slug: str
    description: str | None
    logo_url: str | None = None
    legal_name: str | None = None
    contact_email: str | None = None
    contact_phone: str | None = None
    locale: str = "th"
    default_timezone: str = "Asia/Bangkok"

    model_config = {"from_attributes": True}


class CompanyUsageStatsResponse(BaseModel):
    """Aggregated tenant usage for superadmin dashboards."""

    company_id: UUID
    camera_count: int
    pipeline_count: int
    events_last_30d: int


class CompanyCloneRequest(BaseModel):
    template_company_id: UUID


# ── Location ──


class LocationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    address: str | None = None
    company_id: UUID
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)


class LocationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    address: str | None = None
    is_active: bool | None = None
    map_image_url: str | None = None
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)


class LocationResponse(BaseModel):
    id: UUID
    company_id: UUID
    name: str
    address: str | None
    map_image_url: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Camera ──


class CameraCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    stream_url: str = Field(default="", max_length=2048)
    protocol: str = Field(default="rtsp", pattern=_PROTOCOL_PATTERN)
    description: str | None = None
    company_id: UUID
    location_id: UUID | None = None
    map_pos_x: float | None = Field(default=None, ge=0.0, le=100.0)
    map_pos_y: float | None = Field(default=None, ge=0.0, le=100.0)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    force_hls: bool = Field(default=False)
    is_active: bool = Field(default=True)
    external_id: str | None = Field(default=None, max_length=128)
    tags: list[Any] | dict[str, Any] | None = None

    @model_validator(mode="after")
    def _validate_stream_url_for_protocol(self) -> Self:
        if self.protocol != "browser" and not self.stream_url.strip():
            raise ValueError("stream_url is required unless protocol is browser")
        if self.protocol == "browser" and self.stream_url.strip():
            if parse_browser_feed_id(self.stream_url.strip()) is None:
                raise ValueError(
                    "For protocol browser, leave stream_url empty or use browser://<uuid>"
                )
        return self


class CameraUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    stream_url: str | None = None
    protocol: str | None = Field(default=None, pattern=_PROTOCOL_PATTERN)
    description: str | None = None
    location_id: UUID | None = None
    is_active: bool | None = None
    map_pos_x: float | None = Field(default=None, ge=0.0, le=100.0)
    map_pos_y: float | None = Field(default=None, ge=0.0, le=100.0)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    force_hls: bool | None = None
    external_id: str | None = Field(default=None, max_length=128)
    tags: list[Any] | dict[str, Any] | None = None

    @model_validator(mode="after")
    def _validate_browser_stream_url(self) -> Self:
        if (
            self.protocol == "browser"
            and self.stream_url is not None
            and self.stream_url.strip()
        ):
            if parse_browser_feed_id(self.stream_url.strip()) is None:
                raise ValueError(
                    "stream_url must be browser://<uuid> for protocol browser"
                )
        if self.protocol is not None and self.protocol != "browser":
            if self.stream_url is not None and not self.stream_url.strip():
                raise ValueError("stream_url cannot be empty for this protocol")
        return self


class CameraPreviewStartRequest(BaseModel):
    """Ad-hoc stream probe for camera registration (no pipeline)."""

    stream_url: str = Field(min_length=1, max_length=2048)
    protocol: str = Field(default="rtsp", pattern=_PROTOCOL_PATTERN)
    camera_id: UUID | None = Field(
        default=None,
        description="When set, merge stored stream credentials for this camera into stream_url",
    )


class CameraPreviewSessionResponse(BaseModel):
    preview_session_id: UUID


class CameraPreviewStopResponse(BaseModel):
    """Queued worker stop and removed preview session meta from Redis."""

    stopped: bool = True
    preview_session_id: UUID


class CameraPreviewStatusResponse(BaseModel):
    """Poll while WebSocket is connecting — worker may set ``preview_status=error``."""

    preview_session_id: UUID
    status: str = Field(
        default="active",
        description="active | error (stream_open_failed when worker cannot open URL)",
    )
    preview_error: str | None = None


class CameraResponse(BaseModel):
    id: UUID
    company_id: UUID
    location_id: UUID | None
    name: str
    stream_url: str
    protocol: str
    description: str | None
    is_active: bool
    map_pos_x: float | None = None
    map_pos_y: float | None = None
    latitude: float | None = None
    longitude: float | None = None
    force_hls: bool = False
    preview_image_url: str | None = None
    last_ping_at: datetime | None = None
    connectivity_status: str = "unknown"
    last_ping_latency_ms: int | None = None
    external_id: str | None = None
    tags: list[Any] | dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime
    pipelines_stopped: int = Field(
        default=0,
        description="Running pipelines stopped on last update (always 0 on list/get)",
    )

    model_config = {"from_attributes": True}


class CameraListResponse(BaseModel):
    """Paginated camera list — items + total count for frontend pagination."""

    items: list[CameraResponse]
    total: int


class RecordingChunk(BaseModel):
    """Represents a single recorded video chunk for a camera on a specific date."""

    filename: str
    path: str
    start_time: str
    end_time: str | None = None
    duration_seconds: float | None = None
    size_bytes: int | None = None
    #: ``filesystem`` = ไฟล์ใต้ ``{camera_id}/{date}/`` — ``event`` = คลิปจากเหตุการณ์ (worker แบบ flat ``/clips/...``)
    source: Literal["filesystem", "event"] = "filesystem"
    event_id: UUID | None = None
    event_type: str | None = None
    created_at: datetime | None = None


class RecordingListResponse(BaseModel):
    """Paginated list for playback UI."""

    items: list[RecordingChunk]
    total: int


# ── AI Model ──


def _normalize_model_weight_path(p: str | None) -> str | None:
    """
    แมป /models/foo.pt เป็น /app/models_store/foo.pt ให้สอดคล้องกับ mount Docker.
    ค่าใน DB มิฉะนั้น worker จะมอง path ดิบไม่เจอ
    """
    if p is None:
        return None
    s = p.strip().replace("\\", "/")
    if s.startswith("/models/") and not s.startswith("/app/models_store"):
        s = f"/app/models_store/{s.removeprefix('/models/').lstrip('/')}"
    return s if s else None


class AIModelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    model_type: str = Field(min_length=1, max_length=50)
    file_path: str | None = None
    version: str | None = None
    config: dict[str, Any] | None = None
    algorithm_code: str | None = Field(default=None, max_length=100)
    # None / ละ field = superadmin สร้างให้ทุก company; กำหนด = company เดียว
    company_id: UUID | None = None

    @field_validator("company_id", mode="before")
    @classmethod
    def _coerce_empty_company_id(cls, v: Any) -> Any:
        if v is None or (isinstance(v, str) and v.strip() == ""):
            return None
        return v

    @field_validator("file_path", mode="after")
    @classmethod
    def _normalize_path(cls, v: str | None) -> str | None:
        return _normalize_model_weight_path(v)


class AIModelUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    file_path: str | None = None
    algorithm_code: str | None = Field(default=None, max_length=100)
    version: str | None = None
    config: dict[str, Any] | None = None
    is_active: bool | None = None


class AIModelResponse(BaseModel):
    id: UUID
    company_id: UUID
    name: str
    model_type: str
    file_path: str | None
    algorithm_code: str | None = None
    version: str | None
    config: dict[str, Any] | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    class_list: list[str] | None = None

    model_config = {"from_attributes": True}

    @model_validator(mode="after")
    def _fill_class_list(self) -> Self:
        if self.class_list is None and isinstance(self.config, dict):
            classes = self.config.get("classes")
            if isinstance(classes, list):
                self.class_list = [str(c) for c in classes if str(c).strip()]
        return self


class AIModelSuperadminListItem(AIModelResponse):
    """Superadmin global list row — carries the owning tenant's name so
    duplicate model names across companies are distinguishable."""

    company_name: str | None = None


class AIModelListItemResponse(AIModelResponse):
    """Tenant list row — pipeline usage + validation metrics from ``config``."""

    pipelines_count: int = 0
    map50: float | None = None
    map50_95: float | None = None
    has_promoted_evaluation: bool = False
    file_exists: bool = False
    runtime_ready: bool = False


class AIModelVersionEntry(BaseModel):
    """รายละเอียดน้ำหนัก 1 version — ทั้ง current และ previous."""

    path: str
    changed_at: str | None = None
    changed_by: str | None = None
    label: str | None = None
    file_exists: bool = False
    file_size_bytes: int | None = None
    file_sha256: str | None = None


class AIModelVersionsResponse(BaseModel):
    """น้ำหนักปัจจุบัน + รายการ version ก่อนหน้า (สำหรับ rollback ใน UI)."""

    model_id: UUID
    current_file_path: str | None
    current_file_exists: bool = False
    current_file_size_bytes: int | None = None
    current_file_sha256: str | None = None
    previous_file_paths: list[str]
    versions: list[AIModelVersionEntry] = []


class AIModelVersionCompareResponse(BaseModel):
    """Core compare of two versions of one registry model key."""

    available: bool
    reason: str | None = None
    model_key: str | None = None
    candidate_version: str | None = None
    baseline_version: str | None = None
    candidate_score: float | None = None
    baseline_score: float | None = None
    delta: float | None = None
    passed: bool | None = None
    metric: str | None = None
    status: str | None = None
    compare_id: str | None = None
    synthetic: bool | None = None
    error: str | None = None


class AIModelRollbackRequest(BaseModel):
    """Request body สำหรับ rollback model น้ำหนัก."""

    target_file_path: str = Field(min_length=1, max_length=2048)
    restart_pipelines: bool = Field(
        default=False,
        description="ถ้า True จะ stop → re-start pipeline ที่กำลัง running อยู่กับ model นี้",
    )


class AIModelUploadWeightResponse(BaseModel):
    """Path ใน DB แบบ `/app/models_store/...` ชื่อไฟล์มี prefix UUID — ไม่ทับของเดิม."""

    file_path: str
    original_filename: str


class AIModelStatsTypeRow(BaseModel):
    event_type: str
    count: int


class AIModelStatsDayRow(BaseModel):
    date: str
    count: int


class AIModelStatsResponse(BaseModel):
    model_id: UUID
    company_id: UUID
    days: int
    total_events: int
    avg_confidence: float | None = None
    events_by_day: list[AIModelStatsDayRow]
    top_event_types: list[AIModelStatsTypeRow]


class PipelinePresetResponse(BaseModel):
    preset_code: str
    name: str
    description: str | None = None
    models_required: list[dict[str, Any]]
    ai_config: dict[str, Any]
    # False when any models_required.catalog_key is missing from PLATFORM_MODEL_CATALOG
    # (e.g. th_ppe_plus until weights land). UI disables create-from-preset.
    catalog_ready: bool = True


class PipelineFromPresetCreate(BaseModel):
    preset_code: str
    camera_id: UUID
    name: str | None = Field(default=None, max_length=255)


class PipelineCreate(BaseModel):
    camera_id: UUID
    model_id: UUID
    name: str | None = Field(default=None, max_length=255)
    ai_config: dict[str, Any] | None = None


class PipelineUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    ai_config: dict[str, Any] | None = None
    is_active: bool | None = None


class PipelineResponse(BaseModel):
    id: UUID
    company_id: UUID
    name: str | None = None
    display_name: str | None = None
    camera_id: UUID
    model_id: UUID
    ai_config: dict[str, Any] | None
    config_hash: str | None = None
    is_active: bool
    status: str
    last_error_message: str | None = None
    last_error_at: datetime | None = None
    last_started_at: datetime | None = None
    last_stopped_at: datetime | None = None
    started_by_user_id: UUID | None = None
    active_ai_model_version_id: UUID | None = None
    created_at: datetime
    updated_at: datetime
    model_type: str | None = None
    camera_name: str | None = None
    camera_protocol: str | None = None
    camera_stream_url: str | None = None
    model_name: str | None = None
    location_name: str | None = None

    model_config = {"from_attributes": True}

    @model_validator(mode="after")
    def fill_display_name(self) -> Self:
        if not self.display_name:
            if self.name and self.name.strip():
                self.display_name = self.name.strip()
            elif self.camera_name and self.model_name:
                self.display_name = f"{self.camera_name} — {self.model_name}"
        return self


class PipelineListSummary(BaseModel):
    """Status counts for the current list filters (excludes status filter and pagination)."""

    running: int = 0
    stopped: int = 0
    error: int = 0
    total: int = 0


class PipelineListResponse(BaseModel):
    """Paginated pipeline list — items + total count for frontend pagination."""

    items: list[PipelineResponse]
    total: int
    summary: PipelineListSummary = Field(default_factory=PipelineListSummary)


class PipelineBulkIdsRequest(BaseModel):
    """Up to 100 pipeline IDs for bulk admin actions."""

    pipeline_ids: list[UUID] = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Pipeline UUIDs (tenant-scoped)",
    )


class PipelineBulkActionResponse(BaseModel):
    ok: int = Field(description="Successful operations")
    failed: int = Field(description="Failed operations")
    errors: list[str] = Field(
        default_factory=list,
        description="Per-id error messages (failed items only)",
    )


class PipelineHealthResponse(BaseModel):
    """Worker liveness for a pipeline (Redis TTL key refreshed by inference loop)."""

    pipeline_id: UUID
    db_status: str
    worker_heartbeat: bool
    healthy: bool


class PipelineRunLogResponse(BaseModel):
    id: UUID
    pipeline_id: UUID
    company_id: UUID
    action: str
    status: str
    user_id: UUID | None = None
    worker_id: str | None = None
    ai_model_version_id: UUID | None = None
    error_message: str | None = None
    detail: dict[str, Any] | None = None
    created_at: datetime

    model_config = {"from_attributes": True}
