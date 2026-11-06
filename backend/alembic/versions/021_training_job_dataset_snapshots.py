"""Training jobs keep dataset name after dataset delete (SET NULL FK).

Revision ID: 021_train_job_snapshots
Revises: 020_camera_health
Create Date: 2026-05-21
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision = "021_train_job_snapshots"
down_revision = "020_camera_health"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "training_jobs",
        sa.Column("dataset_name_snapshot", sa.String(200), nullable=True),
    )
    op.add_column(
        "training_jobs",
        sa.Column("dataset_version_label_snapshot", sa.String(80), nullable=True),
    )

    op.execute(
        """
        UPDATE training_jobs t
        SET dataset_name_snapshot = d.name
        FROM datasets d
        WHERE t.dataset_id = d.id AND t.dataset_name_snapshot IS NULL
        """
    )
    op.execute(
        """
        UPDATE training_jobs t
        SET dataset_version_label_snapshot = v.version_label
        FROM dataset_versions v
        WHERE t.dataset_version_id = v.id
          AND t.dataset_version_label_snapshot IS NULL
        """
    )

    op.alter_column(
        "training_jobs", "dataset_id", existing_type=UUID(as_uuid=True), nullable=True
    )

    op.drop_constraint(
        "training_jobs_dataset_id_fkey",
        "training_jobs",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "training_jobs_dataset_id_fkey",
        "training_jobs",
        "datasets",
        ["dataset_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "training_jobs_dataset_id_fkey",
        "training_jobs",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "training_jobs_dataset_id_fkey",
        "training_jobs",
        "datasets",
        ["dataset_id"],
        ["id"],
    )
    op.execute(
        "UPDATE training_jobs SET dataset_id = '00000000-0000-0000-0000-000000000001' "
        "WHERE dataset_id IS NULL"
    )
    op.alter_column(
        "training_jobs", "dataset_id", existing_type=UUID(as_uuid=True), nullable=False
    )
    op.drop_column("training_jobs", "dataset_version_label_snapshot")
    op.drop_column("training_jobs", "dataset_name_snapshot")
