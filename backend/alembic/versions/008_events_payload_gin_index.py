"""Events: GIN index on payload (jsonb_path_ops) for JSONB navigation queries

Spatial heatmap ใช้ ``jsonb_array_elements(payload->'detections')`` on-the-fly
ทำให้ scan ทุก event โดยไม่มี index ครอบ JSONB path. เพิ่ม GIN index แบบ
``jsonb_path_ops`` ซึ่งรองรับ operator ``@>`` ได้เร็วและขนาดเล็กกว่า
``jsonb_ops`` ปกติ — เหมาะกับ filter ``payload->'detections' IS NOT NULL``
และ ``payload @> '{"detections": ...}'``.

Revision ID: 008_events_payload_gin
Revises: 6605a96a7e30
Create Date: 2026-05-19
"""

from alembic import op
from sqlalchemy import text


revision = "008_events_payload_gin"
down_revision = "6605a96a7e30"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_events_payload_gin "
            "ON events USING gin (payload jsonb_path_ops)"
        )
    )


def downgrade() -> None:
    op.execute(text("DROP INDEX IF EXISTS ix_events_payload_gin"))
