"""Add rate_limit_rps to integration_endpoints.

Revision ID: 033_integration_rate_limit
Revises: 032_integration_profile_columns
Create Date: 2026-06-01
"""

import sqlalchemy as sa

from alembic import op

revision = "033_integration_rate_limit"
down_revision = "032_integration_profile_columns"
branch_labels = None
depends_on = None


def _has_column(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return column in {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    if not _has_column("integration_endpoints", "rate_limit_rps"):
        op.add_column(
            "integration_endpoints",
            sa.Column("rate_limit_rps", sa.Integer(), nullable=True),
        )


def downgrade() -> None:
    if _has_column("integration_endpoints", "rate_limit_rps"):
        op.drop_column("integration_endpoints", "rate_limit_rps")
