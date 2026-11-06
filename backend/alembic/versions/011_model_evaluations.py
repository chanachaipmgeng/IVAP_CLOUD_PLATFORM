"""Phase 1.2: model_evaluations table

เก็บผลประเมินโมเดล (mAP, precision, recall, per-class AP, confusion matrix)
แยกออกจาก ``training_jobs.metrics`` JSONB ที่ปัจจุบันเก็บได้แต่ training run เดียว.

โครงสร้าง:
  * ai_model_id (FK)  -- โมเดลที่ถูกประเมิน
  * training_job_id   -- (nullable) ถ้าประเมิน ณ ตอนเทรนเสร็จ
  * dataset_id        -- dataset ที่ใช้ประเมิน
  * dataset_version_id-- (nullable, Phase 3.6) เวอร์ชันของ dataset
  * split             -- 'train' | 'val' | 'test' | 'golden'
  * metrics jsonb     -- mAP50, mAP50-95, precision, recall, F1
  * per_class jsonb   -- {class_name: {AP50, AP50_95, P, R, support}}
  * confusion_matrix  -- jsonb 2D array
  * artifact_dir      -- path ใต้ /model-artifacts/<eval_id>/ (รูป PR curve, confusion matrix PNG)
  * status            -- queued | running | completed | failed
  * error_message     -- failure detail
  * evaluator_user_id -- ใครสั่ง evaluate (nullable เมื่อ system-triggered)

Revision ID: 011_model_evaluations
Revises: 010_events_heatmap_mv
Create Date: 2026-05-19
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision = "011_model_evaluations"
down_revision = "010_events_heatmap_mv"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "model_evaluations",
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
            "ai_model_id",
            UUID(as_uuid=True),
            sa.ForeignKey("ai_models.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "training_job_id",
            UUID(as_uuid=True),
            sa.ForeignKey("training_jobs.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column(
            "dataset_id",
            UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column(
            "dataset_version_id", UUID(as_uuid=True), nullable=True, index=True
        ),  # FK added later in 014
        sa.Column("split", sa.String(20), nullable=False, server_default="val"),
        sa.Column(
            "status", sa.String(20), nullable=False, server_default="queued", index=True
        ),
        sa.Column("metrics", JSONB, nullable=True),
        sa.Column("per_class", JSONB, nullable=True),
        sa.Column("confusion_matrix", JSONB, nullable=True),
        sa.Column("class_names", JSONB, nullable=True),
        sa.Column("artifact_dir", sa.Text, nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column(
            "evaluator_user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
            index=True,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
        ),
    )

    # ค้นหา latest eval ต่อ model ได้รวดเร็ว
    op.create_index(
        "ix_model_evaluations_model_completed",
        "model_evaluations",
        ["ai_model_id", "completed_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_model_evaluations_model_completed", table_name="model_evaluations"
    )
    op.drop_table("model_evaluations")
