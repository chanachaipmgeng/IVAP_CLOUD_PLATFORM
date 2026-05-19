import uuid

from sqlalchemy import Boolean, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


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
    force_hls: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, server_default="false")

    company: Mapped["Company"] = relationship(back_populates="cameras")  # noqa: F821
    location: Mapped["Location | None"] = relationship(back_populates="cameras")  # noqa: F821
    pipelines: Mapped[list["Pipeline"]] = relationship(
        back_populates="camera", cascade="all, delete-orphan"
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
    model_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )
    file_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    company: Mapped["Company"] = relationship(back_populates="ai_models")  # noqa: F821
    pipelines: Mapped[list["Pipeline"]] = relationship(
        back_populates="ai_model", cascade="all, delete-orphan"
    )


class Pipeline(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "pipelines"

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
    ai_config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default="stopped", nullable=False
    )

    camera: Mapped["Camera"] = relationship(back_populates="pipelines")
    ai_model: Mapped["AIModel"] = relationship(back_populates="pipelines")
    events: Mapped[list["Event"]] = relationship(  # noqa: F821
        back_populates="pipeline", cascade="all, delete-orphan"
    )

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
    start_time: Mapped[str | None] = mapped_column(String(20), nullable=True) # e.g. "HH:MM:SS"
    size_bytes: Mapped[int | None] = mapped_column(nullable=True)
    recording_type: Mapped[str] = mapped_column(String(20), default="event", server_default="event")

    camera: Mapped["Camera"] = relationship()
    company: Mapped["Company"] = relationship()
    pipeline: Mapped["Pipeline"] = relationship()
