"""Phase 4.4: Pipeline.shadow_model_id + shadow_detections

Adds an optional A/B-test "shadow" model to each pipeline. When set, the
worker runs the shadow model in parallel with the primary cascade but only
the primary triggers events — shadow predictions go into
``shadow_detections`` for later comparison and promotion.

Revision ID: 018_shadow_model
Revises: 017_training_sweeps
Create Date: 2026-05-19
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID


revision = "018_shadow_model"
down_revision = "017_training_sweeps"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "pipelines",
        sa.Column(
            "shadow_model_id",
            UUID(as_uuid=True),
            sa.ForeignKey("ai_models.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_table(
        "shadow_detections",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column(
            "pipeline_id",
            UUID(as_uuid=True),
            sa.ForeignKey("pipelines.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "frame_ts",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("primary_dets", JSONB, nullable=True),
        sa.Column("shadow_dets", JSONB, nullable=True),
        sa.Column("agreement_iou", sa.Float, nullable=True),
        sa.Column(
            "shadow_model_id",
            UUID(as_uuid=True),
            sa.ForeignKey("ai_models.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_shadow_detections_pipeline_ts",
        "shadow_detections",
        ["pipeline_id", "frame_ts"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_shadow_detections_pipeline_ts", table_name="shadow_detections"
    )
    op.drop_table("shadow_detections")
    op.drop_column("pipelines", "shadow_model_id")
