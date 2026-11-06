"""Phase 4.5: model_promotion_gates

Stores per-company policy for champion-challenger automation. A background
job evaluates pipeline shadow metrics against the gate and auto-promotes
(or raises an alert) when the policy passes.

Revision ID: 019_promotion_gates
Revises: 018_shadow_model
Create Date: 2026-05-19
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision = "019_promotion_gates"
down_revision = "018_shadow_model"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "model_promotion_gates",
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
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("policy", JSONB, nullable=False),
        sa.Column(
            "mode",
            sa.String(20),
            nullable=False,
            server_default="alert",
        ),
        sa.Column(
            "is_active",
            sa.Boolean,
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_table("model_promotion_gates")
