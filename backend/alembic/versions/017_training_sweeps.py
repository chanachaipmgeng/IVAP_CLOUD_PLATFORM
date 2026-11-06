"""Phase 4.3: training_sweeps + TrainingJob.parent_sweep_id FK

Adds a parent table describing a *hyperparameter sweep* (Ultralytics native
``model.tune()`` for MVP — Optuna integration ships in a follow-up) and a
back-pointer from each ``TrainingJob`` row to the sweep that spawned it.

Revision ID: 017_training_sweeps
Revises: 016_ai_model_versions
Create Date: 2026-05-19
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision = "017_training_sweeps"
down_revision = "016_ai_model_versions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "training_sweeps",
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
        sa.Column("base_model", sa.String(200), nullable=False),
        sa.Column("search_space", JSONB, nullable=False),
        sa.Column(
            "strategy",
            sa.String(20),
            nullable=False,
            server_default="ultralytics_tune",
        ),
        sa.Column("n_trials", sa.Integer, nullable=False, server_default="10"),
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            server_default="queued",
        ),
        sa.Column(
            "best_job_id",
            UUID(as_uuid=True),
            sa.ForeignKey("training_jobs.id", ondelete="SET NULL"),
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
    )
    op.create_index(
        "ix_training_sweeps_dataset_id",
        "training_sweeps",
        ["dataset_id"],
    )

    op.add_column(
        "training_jobs",
        sa.Column(
            "parent_sweep_id",
            UUID(as_uuid=True),
            sa.ForeignKey("training_sweeps.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("training_jobs", "parent_sweep_id")
    op.drop_index("ix_training_sweeps_dataset_id", table_name="training_sweeps")
    op.drop_table("training_sweeps")
