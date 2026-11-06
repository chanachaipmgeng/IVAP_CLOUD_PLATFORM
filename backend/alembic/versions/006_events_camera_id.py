"""Denormalized camera_id on events (SRS alignment)

Revision ID: 006_events_camera
Revises: 005_location_map
Create Date: 2026-04-12
"""

import sqlalchemy as sa
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision = "006_events_camera"
down_revision = "005_location_map"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("events", sa.Column("camera_id", UUID(as_uuid=True), nullable=True))
    op.create_index("ix_events_camera_id", "events", ["camera_id"], unique=False)
    op.create_foreign_key(
        "fk_events_camera_id_cameras",
        "events",
        "cameras",
        ["camera_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.execute(
        text(
            "UPDATE events AS e SET camera_id = p.camera_id "
            "FROM pipelines AS p WHERE e.pipeline_id = p.id AND e.camera_id IS NULL"
        )
    )


def downgrade() -> None:
    op.drop_constraint("fk_events_camera_id_cameras", "events", type_="foreignkey")
    op.drop_index("ix_events_camera_id", table_name="events")
    op.drop_column("events", "camera_id")
