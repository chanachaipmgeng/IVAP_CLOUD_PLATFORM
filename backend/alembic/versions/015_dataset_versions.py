"""Phase 3.6: dataset_versions table + TrainingJob.dataset_version_id FK

Introduces an *immutable* snapshot of each dataset that materialises into
``<dataset_storage>/v_<timestamp>/`` on disk. Existing tables keep their
columns so legacy training jobs still work — the new FK and table are
additive.

Revision ID: 015_dataset_versions
Revises: 014_algorithm_config_schema
Create Date: 2026-05-19
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID


revision = "015_dataset_versions"
down_revision = "014_algorithm_config_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "dataset_versions",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column(
            "dataset_id",
            UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_label", sa.String(80), nullable=False),
        sa.Column("storage_path", sa.String(500), nullable=False),
        sa.Column("image_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("manifest", JSONB, nullable=True),
        sa.Column(
            "parent_version_id",
            UUID(as_uuid=True),
            sa.ForeignKey("dataset_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_by",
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
        sa.UniqueConstraint(
            "dataset_id", "version_label", name="uq_dataset_version_label"
        ),
    )
    op.create_index(
        "ix_dataset_versions_dataset_id",
        "dataset_versions",
        ["dataset_id"],
    )

    op.add_column(
        "training_jobs",
        sa.Column(
            "dataset_version_id",
            UUID(as_uuid=True),
            sa.ForeignKey("dataset_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("training_jobs", "dataset_version_id")
    op.drop_index("ix_dataset_versions_dataset_id", table_name="dataset_versions")
    op.drop_table("dataset_versions")
