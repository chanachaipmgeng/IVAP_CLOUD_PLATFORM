"""Phase 1.3: event_feedback table + events.needs_review column

โครงสร้าง active-learning loop:
  * ผู้ใช้กดปุ่ม Correct / False positive / Need correction บน event ใดก็ตาม
    → INSERT แถวใน event_feedback พร้อม verdict + corrected_labels
  * Background task ``feedback_curator`` อ่าน verdict ``false_positive`` 7 วันล่าสุด
    → คัดลอกภาพ snapshot ไป dataset ``{tenant}-hard-negatives`` (annotations ว่าง)
  * ``events.needs_review`` (Phase 1.3) คอลัมน์ใหม่: True เมื่อ pipeline ทำ
    "uncertainty sampling" — confidence ระหว่าง 0.3–0.6 → SOC review queue

Revision ID: 012_event_feedback
Revises: 011_model_evaluations
Create Date: 2026-05-19
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision = "012_event_feedback"
down_revision = "011_model_evaluations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # event_feedback table — verdict + corrected labels
    op.create_table(
        "event_feedback",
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
        # NOTE: events PK is (id, created_at) after migration 009 — store both for FK integrity
        sa.Column("event_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("event_created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "reviewer_user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "verdict",
            sa.String(30),
            nullable=False,
            index=True,
        ),
        sa.Column("corrected_labels", JSONB, nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("sent_to_dataset_id", UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
            index=True,
        ),
    )

    op.create_index(
        "ix_event_feedback_company_verdict_created",
        "event_feedback",
        ["company_id", "verdict", "created_at"],
        unique=False,
    )

    # events.needs_review — uncertainty sampling flag
    op.add_column(
        "events",
        sa.Column(
            "needs_review",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )

    op.create_index(
        "ix_events_needs_review",
        "events",
        ["company_id", "needs_review", "created_at"],
        unique=False,
        postgresql_where=sa.text("needs_review = true"),
    )


def downgrade() -> None:
    op.drop_index("ix_events_needs_review", table_name="events")
    op.drop_column("events", "needs_review")
    op.drop_index(
        "ix_event_feedback_company_verdict_created", table_name="event_feedback"
    )
    op.drop_table("event_feedback")
