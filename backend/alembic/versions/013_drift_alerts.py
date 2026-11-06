"""Phase 1.4: model_drift_alerts table

ตารางเก็บ alert จาก drift detector (KL-divergence ของ confidence histogram
7d vs 30d), silent-failure alert, และ embedding drift (Phase 4.7).

Revision ID: 013_drift_alerts
Revises: 012_event_feedback
Create Date: 2026-05-19
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision = "013_drift_alerts"
down_revision = "012_event_feedback"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "model_drift_alerts",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column(
            "company_id",
            UUID(as_uuid=True),
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "pipeline_id",
            UUID(as_uuid=True),
            sa.ForeignKey("pipelines.id", ondelete="CASCADE"),
            nullable=True,
            index=True,
        ),
        sa.Column(
            "camera_id",
            UUID(as_uuid=True),
            sa.ForeignKey("cameras.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column(
            "ai_model_id",
            UUID(as_uuid=True),
            sa.ForeignKey("ai_models.id", ondelete="CASCADE"),
            nullable=True,
            index=True,
        ),
        # confidence_drift | silent_failure | embedding_drift | detection_rate_anomaly
        sa.Column("alert_type", sa.String(40), nullable=False, index=True),
        sa.Column("metric", sa.String(40), nullable=True),
        sa.Column("baseline_value", sa.Float, nullable=True),
        sa.Column("current_value", sa.Float, nullable=True),
        sa.Column("kl_divergence", sa.Float, nullable=True),
        # info | warning | critical
        sa.Column("severity", sa.String(20), nullable=False, server_default="warning"),
        sa.Column(
            "status", sa.String(20), nullable=False, server_default="open", index=True
        ),  # open | acknowledged | resolved
        sa.Column(
            "acknowledged_by",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("detail", JSONB, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
            index=True,
        ),
    )

    op.create_index(
        "ix_drift_alerts_company_open_created",
        "model_drift_alerts",
        ["company_id", "status", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_drift_alerts_company_open_created", table_name="model_drift_alerts"
    )
    op.drop_table("model_drift_alerts")
