"""Add algorithm_code to ai_models for catalog linking.

Revision ID: 022_ai_model_algorithm_code
Revises: 021_train_job_snapshots
Create Date: 2026-05-20
"""

import sqlalchemy as sa

from alembic import op

revision = "022_ai_model_algorithm_code"
down_revision = "021_train_job_snapshots"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "ai_models",
        sa.Column("algorithm_code", sa.String(100), nullable=True),
    )
    op.create_index(
        "ix_ai_models_algorithm_code",
        "ai_models",
        ["algorithm_code"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_ai_models_algorithm_code", table_name="ai_models")
    op.drop_column("ai_models", "algorithm_code")
