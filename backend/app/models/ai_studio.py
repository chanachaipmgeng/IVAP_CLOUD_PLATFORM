import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Dataset(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "datasets"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("companies.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    image_count: Mapped[int] = mapped_column(Integer, default=0)
    storage_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="uploading")

    images: Mapped[list["DatasetImage"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan"
    )
    training_jobs: Mapped[list["TrainingJob"]] = relationship(back_populates="dataset")
    # Phase 3.6 — immutable snapshots used for reproducible training runs.
    versions: Mapped[list["DatasetVersion"]] = relationship(
        back_populates="dataset",
        cascade="all, delete-orphan",
        foreign_keys="DatasetVersion.dataset_id",
    )


class DatasetVersion(Base, UUIDPrimaryKeyMixin):
    """Immutable snapshot of a :class:`Dataset` materialised under ``storage_path``."""

    __tablename__ = "dataset_versions"

    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_label: Mapped[str] = mapped_column(String(80), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    image_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    manifest: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    parent_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("dataset_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    dataset: Mapped["Dataset"] = relationship(
        back_populates="versions", foreign_keys=[dataset_id]
    )
    training_jobs: Mapped[list["TrainingJob"]] = relationship(
        back_populates="dataset_version",
        foreign_keys="TrainingJob.dataset_version_id",
    )


class DatasetImage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "dataset_images"

    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
    )
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    annotations: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)

    dataset: Mapped["Dataset"] = relationship(back_populates="images")


class TrainingJob(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "training_jobs"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("companies.id"), nullable=False
    )
    dataset_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="SET NULL"),
        nullable=True,
    )
    dataset_name_snapshot: Mapped[str | None] = mapped_column(
        String(200), nullable=True
    )
    dataset_version_label_snapshot: Mapped[str | None] = mapped_column(
        String(80), nullable=True
    )
    # Phase 3.6 — when set, points at the immutable snapshot the job trained on.
    # Nullable for legacy jobs predating dataset versioning.
    dataset_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("dataset_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    base_model: Mapped[str] = mapped_column(String(200), default="yolov8n.pt")
    config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="queued")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    result_model_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    metrics: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Phase 4.3 — sweep parent for HP-tuning runs.
    parent_sweep_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("training_sweeps.id", ondelete="SET NULL"),
        nullable=True,
    )

    dataset: Mapped["Dataset | None"] = relationship(back_populates="training_jobs")
    dataset_version: Mapped["DatasetVersion | None"] = relationship(
        back_populates="training_jobs", foreign_keys=[dataset_version_id]
    )
    parent_sweep: Mapped["TrainingSweep | None"] = relationship(
        back_populates="trials", foreign_keys=[parent_sweep_id]
    )


class TrainingSweep(Base, UUIDPrimaryKeyMixin):
    """Phase 4.3 — describes a hyperparameter sweep over a dataset."""

    __tablename__ = "training_sweeps"

    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("datasets.id", ondelete="CASCADE"),
        nullable=False,
    )
    base_model: Mapped[str] = mapped_column(String(200), nullable=False)
    search_space: Mapped[dict] = mapped_column(JSONB, nullable=False)
    strategy: Mapped[str] = mapped_column(
        String(20), default="ultralytics_tune", server_default="ultralytics_tune"
    )
    n_trials: Mapped[int] = mapped_column(Integer, default=10, server_default="10")
    status: Mapped[str] = mapped_column(
        String(20), default="queued", server_default="queued"
    )
    best_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("training_jobs.id", ondelete="SET NULL", use_alter=True),
        nullable=True,
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    trials: Mapped[list["TrainingJob"]] = relationship(
        back_populates="parent_sweep", foreign_keys="TrainingJob.parent_sweep_id"
    )
