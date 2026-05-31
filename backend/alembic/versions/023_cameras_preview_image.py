"""Add preview_image_url to cameras for grid card thumbnails.

Revision ID: 023_cameras_preview_image
Revises: 022_ai_model_algorithm_code
Create Date: 2026-05-31
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "023_cameras_preview_image"
down_revision = "022_ai_model_algorithm_code"
branch_labels = None
depends_on = None


def _has_column(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = inspect(bind)
    return any(c["name"] == column for c in insp.get_columns(table))


def upgrade() -> None:
    if not _has_column("cameras", "preview_image_url"):
        op.add_column(
            "cameras",
            sa.Column("preview_image_url", sa.Text(), nullable=True),
        )


def downgrade() -> None:
    if _has_column("cameras", "preview_image_url"):
        op.drop_column("cameras", "preview_image_url")
