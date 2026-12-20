import uuid
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.event import Event
    from app.models.setting import CompanySetting
    from app.models.user import User
    from app.models.vision import AIModel, Camera


class Company(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "companies"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False, index=True
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    plan_tier: Mapped[str] = mapped_column(
        String(32), nullable=False, default="standard", server_default="standard"
    )
    max_cameras: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_pipelines: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_concurrent_running_pipelines: Mapped[int] = mapped_column(
        Integer, nullable=False, default=10, server_default="10"
    )
    max_storage_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    default_timezone: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="Asia/Bangkok",
        server_default="Asia/Bangkok",
    )
    logo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    legal_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    locale: Mapped[str] = mapped_column(
        String(16), nullable=False, default="th", server_default="th"
    )
    feature_overrides: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    usage_quotas: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    locations: Mapped[list["Location"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    users: Mapped[list["User"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    cameras: Mapped[list["Camera"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    ai_models: Mapped[list["AIModel"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    events: Mapped[list["Event"]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    settings: Mapped["CompanySetting | None"] = relationship(
        back_populates="company", cascade="all, delete-orphan", uselist=False
    )


class Location(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "locations"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    map_image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    company: Mapped["Company"] = relationship(back_populates="locations")
    cameras: Mapped[list["Camera"]] = relationship(
        back_populates="location", cascade="all, delete-orphan"
    )
