"""Location floor plan URL and camera map positions for E-Map

Revision ID: 005_location_map
Revises: 004_audit_logs
Create Date: 2026-04-12
"""

import sqlalchemy as sa

from alembic import op

revision = "005_location_map"
down_revision = "004_audit_logs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("locations", sa.Column("map_image_url", sa.Text(), nullable=True))
    op.add_column("cameras", sa.Column("map_pos_x", sa.Float(), nullable=True))
    op.add_column("cameras", sa.Column("map_pos_y", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("cameras", "map_pos_y")
    op.drop_column("cameras", "map_pos_x")
    op.drop_column("locations", "map_image_url")
