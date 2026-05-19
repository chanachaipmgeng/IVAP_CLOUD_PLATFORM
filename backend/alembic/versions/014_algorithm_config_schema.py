"""Phase 3.5: algorithm_definitions.config_schema (JSON Schema)

Adds a nullable JSONB ``config_schema`` column to ``algorithm_definitions``
so the frontend can render a schema-driven config form for each algorithm
instead of asking users to type raw JSON. Keeping the column nullable lets
us roll out the schemas incrementally — anything without a schema falls
back to the existing free-form JSON textarea on the frontend.

Revision ID: 014_algorithm_config_schema
Revises: 013_drift_alerts
Create Date: 2026-05-19
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision = "014_algorithm_config_schema"
down_revision = "013_drift_alerts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "algorithm_definitions",
        sa.Column("config_schema", JSONB, nullable=True),
    )


def downgrade() -> None:
    op.drop_column("algorithm_definitions", "config_schema")
