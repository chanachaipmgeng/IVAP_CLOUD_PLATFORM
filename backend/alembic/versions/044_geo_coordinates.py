"""Add latitude/longitude to cameras and locations for Command Center map.

Revision ID: 044_geo_coordinates
Revises: 043_company_security_policy
"""

import sqlalchemy as sa

from alembic import op

revision = "044_geo_coordinates"
down_revision = "043_company_security_policy"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("cameras", sa.Column("latitude", sa.Float(), nullable=True))
    op.add_column("cameras", sa.Column("longitude", sa.Float(), nullable=True))
    op.add_column("locations", sa.Column("latitude", sa.Float(), nullable=True))
    op.add_column("locations", sa.Column("longitude", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("locations", "longitude")
    op.drop_column("locations", "latitude")
    op.drop_column("cameras", "longitude")
    op.drop_column("cameras", "latitude")
