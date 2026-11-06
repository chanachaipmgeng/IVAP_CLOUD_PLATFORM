"""Phase 4 integration: contract_version and batch delivery settings.

Revision ID: 034_integration_phase4
Revises: 033_integration_rate_limit
Create Date: 2026-06-01
"""

import sqlalchemy as sa

from alembic import op

revision = "034_integration_phase4"
down_revision = "033_integration_rate_limit"
branch_labels = None
depends_on = None


def _has_column(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return column in {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    if not _has_column("integration_endpoints", "contract_version"):
        op.add_column(
            "integration_endpoints",
            sa.Column(
                "contract_version",
                sa.String(length=20),
                server_default="1",
                nullable=False,
            ),
        )
    if not _has_column("integration_endpoints", "batch_enabled"):
        op.add_column(
            "integration_endpoints",
            sa.Column(
                "batch_enabled",
                sa.Boolean(),
                server_default="false",
                nullable=False,
            ),
        )
    if not _has_column("integration_endpoints", "batch_max_events"):
        op.add_column(
            "integration_endpoints",
            sa.Column(
                "batch_max_events",
                sa.Integer(),
                server_default="10",
                nullable=False,
            ),
        )
    if not _has_column("integration_endpoints", "batch_flush_seconds"):
        op.add_column(
            "integration_endpoints",
            sa.Column(
                "batch_flush_seconds",
                sa.Integer(),
                server_default="5",
                nullable=False,
            ),
        )


def downgrade() -> None:
    for col in (
        "batch_flush_seconds",
        "batch_max_events",
        "batch_enabled",
        "contract_version",
    ):
        if _has_column("integration_endpoints", col):
            op.drop_column("integration_endpoints", col)
