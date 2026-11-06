"""Phase 5 integration: transport_type and transport_config.

Revision ID: 035_integration_transport
Revises: 034_integration_phase4
Create Date: 2026-06-01
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "035_integration_transport"
down_revision = "034_integration_phase4"
branch_labels = None
depends_on = None


def _has_column(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return column in {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    if not _has_column("integration_endpoints", "transport_type"):
        op.add_column(
            "integration_endpoints",
            sa.Column(
                "transport_type",
                sa.String(length=30),
                server_default="http_webhook",
                nullable=False,
            ),
        )
    if not _has_column("integration_endpoints", "transport_config"):
        op.add_column(
            "integration_endpoints",
            sa.Column("transport_config", JSONB(), nullable=True),
        )


def downgrade() -> None:
    for col in ("transport_config", "transport_type"):
        if _has_column("integration_endpoints", col):
            op.drop_column("integration_endpoints", col)
