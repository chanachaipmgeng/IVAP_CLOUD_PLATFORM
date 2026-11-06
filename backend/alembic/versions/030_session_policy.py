"""Add tenant session_policy JSONB to company_settings.

Revision ID: 030_session_policy
Revises: 029_rbac_backfill
Create Date: 2026-05-31
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "030_session_policy"
down_revision = "029_rbac_backfill"
branch_labels = None
depends_on = None


def _has_column(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return column in {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    if not _has_column("company_settings", "session_policy"):
        op.add_column(
            "company_settings",
            sa.Column("session_policy", JSONB(), nullable=True),
        )


def downgrade() -> None:
    if _has_column("company_settings", "session_policy"):
        op.drop_column("company_settings", "session_policy")
