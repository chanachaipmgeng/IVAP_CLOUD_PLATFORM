"""Phase 6 integration: media_delivery_mode for multipart / S3 presigned URLs.

Revision ID: 036_integration_media_delivery
Revises: 035_integration_transport
Create Date: 2026-06-01
"""

import sqlalchemy as sa

from alembic import op

revision = "036_integration_media_delivery"
down_revision = "035_integration_transport"
branch_labels = None
depends_on = None


def _has_column(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return column in {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    if not _has_column("integration_endpoints", "media_delivery_mode"):
        op.add_column(
            "integration_endpoints",
            sa.Column(
                "media_delivery_mode",
                sa.String(length=30),
                server_default="url",
                nullable=False,
            ),
        )


def downgrade() -> None:
    if _has_column("integration_endpoints", "media_delivery_mode"):
        op.drop_column("integration_endpoints", "media_delivery_mode")
