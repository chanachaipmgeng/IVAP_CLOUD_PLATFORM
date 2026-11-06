"""Add auth_blob and mapping_profile to integration_endpoints.

Revision ID: 032_integration_profile_columns
Revises: 031_data_integrations
Create Date: 2026-06-01
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "032_integration_profile_columns"
down_revision = "031_data_integrations"
branch_labels = None
depends_on = None


def _has_column(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return column in {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    if not _has_column("integration_endpoints", "auth_blob"):
        op.add_column(
            "integration_endpoints", sa.Column("auth_blob", sa.Text(), nullable=True)
        )
    if not _has_column("integration_endpoints", "mapping_profile"):
        op.add_column(
            "integration_endpoints",
            sa.Column("mapping_profile", JSONB(), nullable=True),
        )


def downgrade() -> None:
    if _has_column("integration_endpoints", "mapping_profile"):
        op.drop_column("integration_endpoints", "mapping_profile")
    if _has_column("integration_endpoints", "auth_blob"):
        op.drop_column("integration_endpoints", "auth_blob")
