import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.event import Event
    from app.models.stream_credential import StreamCredential
    from app.models.tenant import Company, Location


class Camera(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "cameras"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("locations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    stream_url: Mapped[str] = mapped_column(Text, nullable=False)
    protocol: Mapped[str] = mapped_column(
        String(20), nullable=False, default="rtsp", server_default="rtsp"
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    map_pos_x: Mapped[float | None] = mapped_column(Float, nullable=True)
    map_pos_y: Mapped[float | None] = mapped_column(Float, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    force_hls: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, server_default="false"
    )
    preview_image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_ping_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    connectivity_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="unknown", server_default="unknown"
    )
    last_ping_latency_ms: Mapped[int | None] = mapped_column(nullable=True)
    external_id: Mapped[str | None] = mapped_column(
        String(128), nullable=True, index=True
    )
    tags: Mapped[dict | list | None] = mapped_column(JSONB, nullable=True)

    company: Mapped["Company"] = relationship(back_populates="cameras")
    location: Mapped["Location | None"] = relationship(back_populates="cameras")
    pipelines: Mapped[list["Pipeline"]] = relationship(
        back_populates="camera", cascade="all, delete-orphan"
    )
    stream_credential: Mapped["StreamCredential | None"] = relationship(
        back_populates="camera",
        cascade="all, delete-orphan",
        uselist=False,
    )


class AIModel(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_models"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    model_type: Mapped[str] = mapped_column(String(50), nullable=False)
    file_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    algorithm_code: Mapped[str | None] = mapped_column(
        String(100), nullable=True, index=True
    )
    version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    company: Mapped["Company"] = relationship(back_populates="ai_models")
    pipelines: Mapped[list["Pipeline"]] = relationship(
        back_populates="ai_model",
        cascade="all, delete-orphan",
        # Disambiguate from Pipeline.shadow_model_id (Phase 4.4) which also
        # FKs into ``ai_models.id`` — the primary back_populates relationship
        # should follow ``model_id`` only.
        foreign_keys="Pipeline.model_id",
    )
    versions: Mapped[list["AIModelVersion"]] = relationship(
        back_populates="ai_model",
        cascade="all, delete-orphan",
    )


class AIModelVersion(UUIDPrimaryKeyMixin, Base):
    """Immutable record describing a single weight artefact attached to an :class:`AIModel`.

    Governance fields (``storage_uri``, ``class_list``, ``metrics``,
    ``dataset_version_id``) form the Phase-2 model registry surface — see
    ``docs/model-registry.md``.
    """

    __tablename__ = "ai_model_versions"

    ai_model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ai_models.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_sha256: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True
    )
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    source: Mapped[str] = mapped_column(
        String(20), nullable=False, default="upload", server_default="upload"
    )
    trained_from_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("training_jobs.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    is_current: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, server_default="false"
    )
    # Phase-2 model registry — canonical weight identity (file:// or s3://).
    storage_uri: Mapped[str | None] = mapped_column(
        String(1024), nullable=True, index=True
    )
    class_list: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    metrics: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    dataset_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("dataset_versions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    ai_model: Mapped["AIModel"] = relationship(back_populates="versions")


class Pipeline(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "pipelines"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    camera_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cameras.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ai_models.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Phase 4.4 — optional shadow/challenger model run in parallel for A/B tests.
    shadow_model_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ai_models.id", ondelete="SET NULL"),
        nullable=True,
    )
    ai_config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    config_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="stopped", nullable=False)
    last_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_error_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_stopped_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    started_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    active_ai_model_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ai_model_versions.id", ondelete="SET NULL"),
        nullable=True,
    )

    camera: Mapped["Camera"] = relationship(back_populates="pipelines")
    ai_model: Mapped["AIModel"] = relationship(
        back_populates="pipelines",
        foreign_keys=[model_id],
    )
    shadow_model: Mapped["AIModel | None"] = relationship(
        foreign_keys=[shadow_model_id]
    )
    events: Mapped[list["Event"]] = relationship(
        back_populates="pipeline", cascade="all, delete-orphan"
    )

    @property
    def display_name(self) -> str | None:
        if self.name and self.name.strip():
            return self.name.strip()
        cam = getattr(self, "camera", None)
        mdl = getattr(self, "ai_model", None)
        if cam is not None and mdl is not None:
            return f"{cam.name} — {mdl.name}"
        return None

    @property
    def model_type(self) -> str | None:
        """Primary AIModel.model_type (for API/UI e.g. Face Monitor pipeline filter)."""
        m = getattr(self, "ai_model", None)
        return m.model_type if m is not None else None

    @property
    def camera_name(self) -> str | None:
        c = getattr(self, "camera", None)
        return c.name if c is not None else None

    @property
    def camera_protocol(self) -> str | None:
        c = getattr(self, "camera", None)
        return c.protocol if c is not None else None

    @property
    def camera_stream_url(self) -> str | None:
        c = getattr(self, "camera", None)
        return c.stream_url if c is not None else None

    @property
    def model_name(self) -> str | None:
        m = getattr(self, "ai_model", None)
        return m.name if m is not None else None

    @property
    def location_name(self) -> str | None:
        c = getattr(self, "camera", None)
        if c is None:
            return None
        loc = getattr(c, "location", None)
        return loc.name if loc is not None else None


class ShadowDetection(UUIDPrimaryKeyMixin, Base):
    """Phase 4.4 — paired primary vs shadow detections for offline comparison."""

    __tablename__ = "shadow_detections"

    pipeline_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pipelines.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    frame_ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    primary_dets: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    shadow_dets: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    agreement_iou: Mapped[float | None] = mapped_column(Float, nullable=True)
    shadow_model_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ai_models.id", ondelete="SET NULL"),
        nullable=True,
    )


class VideoRecording(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "video_recordings"

    camera_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cameras.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    pipeline_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pipelines.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    file_path: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    start_time: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )  # e.g. "HH:MM:SS"
    size_bytes: Mapped[int | None] = mapped_column(nullable=True)
    recording_type: Mapped[str] = mapped_column(
        String(20), default="event", server_default="event"
    )

    camera: Mapped["Camera"] = relationship()
    company: Mapped["Company"] = relationship()
    pipeline: Mapped["Pipeline"] = relationship()
