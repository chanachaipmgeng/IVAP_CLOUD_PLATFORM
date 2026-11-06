"""Phase 3.7: ai_model_versions table with sha256 + size + source tracking

Replaces the JSONB ``config.previous_file_paths`` list with a first-class
row-per-weight table. The migration is *additive*: callers keep dual-writing
to both surfaces for at least one release so legacy clients can still read
``previous_file_paths``. A future migration drops the JSONB field once the
table is the source of truth.

Revision ID: 016_ai_model_versions
Revises: 015_dataset_versions
Create Date: 2026-05-19
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision = "016_ai_model_versions"
down_revision = "015_dataset_versions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_model_versions",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column(
            "ai_model_id",
            UUID(as_uuid=True),
            sa.ForeignKey("ai_models.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_label", sa.String(80), nullable=True),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column("file_sha256", sa.String(64), nullable=True),
        sa.Column("file_size_bytes", sa.BigInteger, nullable=True),
        sa.Column(
            "source",
            sa.String(20),
            nullable=False,
            server_default="upload",
        ),
        sa.Column(
            "trained_from_job_id",
            UUID(as_uuid=True),
            sa.ForeignKey("training_jobs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_by_user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "is_current",
            sa.Boolean,
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.create_index(
        "ix_ai_model_versions_ai_model_id",
        "ai_model_versions",
        ["ai_model_id"],
    )
    op.create_index(
        "ix_ai_model_versions_sha256",
        "ai_model_versions",
        ["file_sha256"],
    )


def downgrade() -> None:
    op.drop_index("ix_ai_model_versions_sha256", table_name="ai_model_versions")
    op.drop_index("ix_ai_model_versions_ai_model_id", table_name="ai_model_versions")
    op.drop_table("ai_model_versions")
