"""API key rotation grace columns (previous hash + grace_until).

Revision ID: 045_api_key_rotation
Revises: 044_geo_coordinates
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "045_api_key_rotation"
down_revision: str | None = "044_geo_coordinates"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "api_keys",
        sa.Column("previous_key_hash", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "api_keys",
        sa.Column("previous_prefix", sa.String(length=10), nullable=True),
    )
    op.add_column(
        "api_keys",
        sa.Column("grace_until", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("api_keys", "grace_until")
    op.drop_column("api_keys", "previous_prefix")
    op.drop_column("api_keys", "previous_key_hash")
