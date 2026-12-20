import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.tenant import Company


class CompanySetting(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "company_settings"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    line_notify_token: Mapped[str | None] = mapped_column(String(255), nullable=True)
    webhook_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    notification_enabled: Mapped[bool] = mapped_column(default=False, nullable=False)
    notification_channels: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    ai_default_config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    retention_policy: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    session_policy: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    #: Tenant security policy: {"mfa_required_roles": [role_code, ...]} — merged
    #: on top of the MFA_REQUIRED_ROLES platform floor (mfa_policy_service).
    security_policy: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    #: Tenant-wide event-sound registry: default sound, per-type sounds, custom
    #: sounds, and detection toast duration (default seconds + per-type overrides).
    sound_registry: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    company: Mapped["Company"] = relationship(back_populates="settings")
