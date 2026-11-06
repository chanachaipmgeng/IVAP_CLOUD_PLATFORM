"""Outbound integration endpoints and delivery queue rows."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class IntegrationEndpoint(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "integration_endpoints"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    enabled: Mapped[bool] = mapped_column(
        default=True, nullable=False, server_default="true"
    )
    endpoint_url: Mapped[str] = mapped_column(Text, nullable=False)
    auth_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="none", server_default="none"
    )
    auth_blob: Mapped[str | None] = mapped_column(Text, nullable=True)
    auth_config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    custom_headers: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    event_filter: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    mapping_profile: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    payload_mode: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="canonical_v1",
        server_default="canonical_v1",
    )
    timeout_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=10, server_default="10"
    )
    max_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=5, server_default="5"
    )
    backoff_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=2, server_default="2"
    )
    rate_limit_rps: Mapped[int | None] = mapped_column(Integer, nullable=True)
    contract_version: Mapped[str] = mapped_column(
        String(20), nullable=False, default="1", server_default="1"
    )
    batch_enabled: Mapped[bool] = mapped_column(
        default=False, nullable=False, server_default="false"
    )
    batch_max_events: Mapped[int] = mapped_column(
        Integer, nullable=False, default=10, server_default="10"
    )
    batch_flush_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=5, server_default="5"
    )
    transport_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="http_webhook",
        server_default="http_webhook",
    )
    transport_config: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    media_delivery_mode: Mapped[str] = mapped_column(
        String(30), nullable=False, default="url", server_default="url"
    )


class IntegrationDelivery(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "integration_deliveries"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    integration_endpoint_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("integration_endpoints.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # NOTE: events is partitioned by created_at; on PostgreSQL deployments without
    # a global unique constraint on events.id we keep this as a logical reference
    # (indexed UUID) instead of a hard FK constraint.
    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default="pending",
        index=True,
    )
    attempt_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    next_retry_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    response_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_body_snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_preview: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(160), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
