"""Enterprise P3 — camera connectivity + stream_credentials.

Revision ID: 026_enterprise_camera_ops
Revises: 025_enterprise_pipeline_ops
Create Date: 2026-05-31
"""

import sqlalchemy as sa
from sqlalchemy import inspect
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision = "026_enterprise_camera_ops"
down_revision = "025_enterprise_pipeline_ops"
branch_labels = None
depends_on = None


def _has_column(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = inspect(bind)
    return any(c["name"] == column for c in insp.get_columns(table))


def _has_table(table: str) -> bool:
    bind = op.get_bind()
    insp = inspect(bind)
    return table in insp.get_table_names()


def upgrade() -> None:
    if not _has_column("cameras", "last_ping_at"):
        op.add_column(
            "cameras",
            sa.Column("last_ping_at", sa.DateTime(timezone=True), nullable=True),
        )
    if not _has_column("cameras", "connectivity_status"):
        op.add_column(
            "cameras",
            sa.Column(
                "connectivity_status",
                sa.String(length=20),
                nullable=False,
                server_default="unknown",
            ),
        )
    if not _has_column("cameras", "last_ping_latency_ms"):
        op.add_column(
            "cameras",
            sa.Column("last_ping_latency_ms", sa.Integer(), nullable=True),
        )
    if not _has_column("cameras", "external_id"):
        op.add_column(
            "cameras",
            sa.Column("external_id", sa.String(length=128), nullable=True),
        )
        op.create_index("ix_cameras_external_id", "cameras", ["external_id"])
    if not _has_column("cameras", "tags"):
        op.add_column("cameras", sa.Column("tags", JSONB(), nullable=True))

    if not _has_table("stream_credentials"):
        op.create_table(
            "stream_credentials",
            sa.Column("id", UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "camera_id",
                UUID(as_uuid=True),
                sa.ForeignKey("cameras.id", ondelete="CASCADE"),
                nullable=False,
                unique=True,
            ),
            sa.Column(
                "company_id",
                UUID(as_uuid=True),
                sa.ForeignKey("companies.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("credential_blob", sa.Text(), nullable=False),
            sa.Column("username_hint", sa.String(length=64), nullable=True),
            sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
        )
        op.create_index(
            "ix_stream_credentials_company_id",
            "stream_credentials",
            ["company_id"],
        )


def downgrade() -> None:
    if _has_table("stream_credentials"):
        op.drop_index(
            "ix_stream_credentials_company_id", table_name="stream_credentials"
        )
        op.drop_table("stream_credentials")
    if _has_column("cameras", "tags"):
        op.drop_column("cameras", "tags")
    if _has_column("cameras", "external_id"):
        op.drop_index("ix_cameras_external_id", table_name="cameras")
        op.drop_column("cameras", "external_id")
    for col in ("last_ping_latency_ms", "connectivity_status", "last_ping_at"):
        if _has_column("cameras", col):
            op.drop_column("cameras", col)
