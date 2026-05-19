from sqlalchemy import Boolean, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class AlgorithmDefinition(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "algorithm_definitions"

    code: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    model_type: Mapped[str] = mapped_column(String(50), nullable=False)
    default_weights: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # Phase 3.5 — JSON Schema (Draft 7) describing the algorithm's ``ai_config``
    # so the frontend can render a typed form for each cascade row instead of
    # raw JSON. Nullable: when missing, the UI falls back to a textarea.
    config_schema: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    supported_events: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    icon: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
