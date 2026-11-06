"""Add ui_preferences JSONB column to users table.

Revision ID: 039_user_ui_preferences
Revises: 038_audit_logs_immutable
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "039_user_ui_preferences"
down_revision = "038_audit_logs_immutable"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("ui_preferences", postgresql.JSONB, nullable=True),
    )


def downgrade() -> None:
    op.drop_column("users", "ui_preferences")
