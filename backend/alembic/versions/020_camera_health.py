"""Phase 4.6: camera_health_scores

Per-camera rolling quality metrics (FPS, last event, average detection
confidence, blur, brightness baseline). The worker writes one row per
camera per hour; the dashboard aggregates the latest snapshot into a
heatmap so SOC operators can spot cameras that drifted off baseline.

Revision ID: 020_camera_health
Revises: 019_promotion_gates
Create Date: 2026-05-19
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision = "020_camera_health"
down_revision = "019_promotion_gates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "camera_health_scores",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column(
            "camera_id",
            UUID(as_uuid=True),
            sa.ForeignKey("cameras.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "company_id",
            UUID(as_uuid=True),
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "bucket_ts",
            sa.DateTime(timezone=True),
            nullable=False,
            index=True,
        ),
        sa.Column("avg_fps", sa.Float, nullable=True),
        sa.Column("avg_confidence", sa.Float, nullable=True),
        sa.Column("blur_score", sa.Float, nullable=True),
        sa.Column("brightness", sa.Float, nullable=True),
        sa.Column("last_event_ts", sa.DateTime(timezone=True), nullable=True),
        sa.Column("frame_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("event_count", sa.Integer, nullable=False, server_default="0"),
        sa.UniqueConstraint(
            "camera_id", "bucket_ts", name="uq_camera_health_camera_bucket"
        ),
    )


def downgrade() -> None:
    op.drop_table("camera_health_scores")
