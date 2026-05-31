"""Enterprise P4 — event traceability + notification_deliveries.

Revision ID: 027_enterprise_event_trace
Revises: 026_enterprise_camera_ops
Create Date: 2026-05-31
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "027_enterprise_event_trace"
down_revision = "026_enterprise_camera_ops"
branch_labels = None
depends_on = None


def _has_column(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = inspect(bind)
    return any(c["name"] == column for c in insp.get_columns(table))


def _has_table(table: str) -> bool:
    bind = op.get_bind()
    insp = inspect(bind)
    return table in insp.get_table_names()


def upgrade() -> None:
    if not _has_column("events", "ai_model_version_id"):
        op.add_column(
            "events",
            sa.Column("ai_model_version_id", UUID(as_uuid=True), nullable=True),
        )
        op.create_foreign_key(
            "fk_events_ai_model_version_id",
            "events",
            "ai_model_versions",
            ["ai_model_version_id"],
            ["id"],
            ondelete="SET NULL",
        )
    if not _has_column("events", "dedup_key"):
        op.add_column(
            "events",
            sa.Column("dedup_key", sa.String(length=128), nullable=True),
        )
        op.create_index("ix_events_dedup_key", "events", ["dedup_key"])
    if not _has_column("events", "severity"):
        op.add_column(
            "events",
            sa.Column(
                "severity",
                sa.String(length=20),
                nullable=False,
                server_default="info",
            ),
        )
    if not _has_column("events", "assigned_to"):
        op.add_column(
            "events",
            sa.Column("assigned_to", UUID(as_uuid=True), nullable=True),
        )
        op.create_foreign_key(
            "fk_events_assigned_to",
            "events",
            "users",
            ["assigned_to"],
            ["id"],
            ondelete="SET NULL",
        )
    if not _has_column("events", "sla_due_at"):
        op.add_column(
            "events",
            sa.Column("sla_due_at", sa.DateTime(timezone=True), nullable=True),
        )

    if not _has_table("notification_deliveries"):
        op.create_table(
            "notification_deliveries",
            sa.Column("id", UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "company_id",
                UUID(as_uuid=True),
                sa.ForeignKey("companies.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "event_id",
                UUID(as_uuid=True),
                sa.ForeignKey("events.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("channel", sa.String(length=32), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False),
            sa.Column("latency_ms", sa.Float(), nullable=True),
            sa.Column("error_detail", sa.Text(), nullable=True),
            sa.Column("detail", JSONB(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
        )
        op.create_index(
            "ix_notification_deliveries_company_id",
            "notification_deliveries",
            ["company_id"],
        )
        op.create_index(
            "ix_notification_deliveries_event_id",
            "notification_deliveries",
            ["event_id"],
        )
        op.create_index(
            "ix_notification_deliveries_created_at",
            "notification_deliveries",
            ["created_at"],
        )


def downgrade() -> None:
    if _has_table("notification_deliveries"):
        op.drop_index(
            "ix_notification_deliveries_created_at",
            table_name="notification_deliveries",
        )
        op.drop_index(
            "ix_notification_deliveries_event_id",
            table_name="notification_deliveries",
        )
        op.drop_index(
            "ix_notification_deliveries_company_id",
            table_name="notification_deliveries",
        )
        op.drop_table("notification_deliveries")
    if _has_column("events", "sla_due_at"):
        op.drop_column("events", "sla_due_at")
    if _has_column("events", "assigned_to"):
        op.drop_constraint("fk_events_assigned_to", "events", type_="foreignkey")
        op.drop_column("events", "assigned_to")
    if _has_column("events", "severity"):
        op.drop_column("events", "severity")
    if _has_column("events", "dedup_key"):
        op.drop_index("ix_events_dedup_key", table_name="events")
        op.drop_column("events", "dedup_key")
    if _has_column("events", "ai_model_version_id"):
        op.drop_constraint(
            "fk_events_ai_model_version_id", "events", type_="foreignkey"
        )
        op.drop_column("events", "ai_model_version_id")
