"""Extend ai_model_versions for model-registry governance fields.

Adds storage_uri (file:// or s3://), class_list, metrics JSON, and optional
dataset_version_id so weight identity can be registered without a parallel table.

Revision ID: 045_model_registry_governance
Revises: 044_geo_coordinates
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision = "045_model_registry_governance"
down_revision = "044_geo_coordinates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "ai_model_versions",
        sa.Column("storage_uri", sa.String(length=1024), nullable=True),
    )
    op.add_column(
        "ai_model_versions",
        sa.Column("class_list", JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "ai_model_versions",
        sa.Column("metrics", JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "ai_model_versions",
        sa.Column("dataset_version_id", UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_ai_model_versions_dataset_version_id",
        "ai_model_versions",
        "dataset_versions",
        ["dataset_version_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_ai_model_versions_storage_uri",
        "ai_model_versions",
        ["storage_uri"],
    )
    op.create_index(
        "ix_ai_model_versions_dataset_version_id",
        "ai_model_versions",
        ["dataset_version_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ai_model_versions_dataset_version_id", table_name="ai_model_versions"
    )
    op.drop_index("ix_ai_model_versions_storage_uri", table_name="ai_model_versions")
    op.drop_constraint(
        "fk_ai_model_versions_dataset_version_id",
        "ai_model_versions",
        type_="foreignkey",
    )
    op.drop_column("ai_model_versions", "dataset_version_id")
    op.drop_column("ai_model_versions", "metrics")
    op.drop_column("ai_model_versions", "class_list")
    op.drop_column("ai_model_versions", "storage_uri")
