"""Usage daily rollups, company usage_quotas, PDPA erasure_requests + RLS.

Revision ID: 046_usage_metering_pdpa
Revises: 045_model_registry_governance
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision = "046_usage_metering_pdpa"
down_revision = "045_model_registry_governance"
branch_labels = None
depends_on = None

POLICY_NAME = "ivap_tenant_isolation"
TENANT_PREDICATE = (
    "company_id IS NULL "
    "OR NULLIF(current_setting('app.current_company_id', true), '') IS NULL "
    "OR company_id = NULLIF(current_setting('app.current_company_id', true), '')::uuid"
)


def _enable_rls(table: str) -> None:
    op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')
    op.execute(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY')
    op.execute(f'DROP POLICY IF EXISTS {POLICY_NAME} ON "{table}"')
    op.execute(
        f'CREATE POLICY {POLICY_NAME} ON "{table}" '
        f"AS PERMISSIVE FOR ALL "
        f"USING ({TENANT_PREDICATE}) "
        f"WITH CHECK ({TENANT_PREDICATE})"
    )


def upgrade() -> None:
    op.add_column(
        "companies",
        sa.Column("usage_quotas", JSONB(), nullable=True),
    )

    op.create_table(
        "usage_daily_rollups",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "company_id",
            UUID(as_uuid=True),
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("usage_date", sa.Date(), nullable=False),
        sa.Column(
            "camera_hours",
            sa.Float(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "inference_count",
            sa.BigInteger(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "event_count",
            sa.BigInteger(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "company_id", "usage_date", name="uix_usage_daily_company_date"
        ),
    )
    op.create_index(
        "ix_usage_daily_rollups_company_id",
        "usage_daily_rollups",
        ["company_id"],
    )
    op.create_index(
        "ix_usage_daily_rollups_usage_date",
        "usage_daily_rollups",
        ["usage_date"],
    )

    op.create_table(
        "erasure_requests",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "company_id",
            UUID(as_uuid=True),
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "requested_by_user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "subject_user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "scope",
            sa.String(length=32),
            nullable=False,
            server_default="user",
        ),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "approved_by_user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("evidence", JSONB(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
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
        "ix_erasure_requests_company_id", "erasure_requests", ["company_id"]
    )
    op.create_index("ix_erasure_requests_status", "erasure_requests", ["status"])
    op.create_index(
        "ix_erasure_requests_subject_user_id",
        "erasure_requests",
        ["subject_user_id"],
    )

    _enable_rls("usage_daily_rollups")
    _enable_rls("erasure_requests")


def downgrade() -> None:
    for table in ("erasure_requests", "usage_daily_rollups"):
        op.execute(f'DROP POLICY IF EXISTS {POLICY_NAME} ON "{table}"')
        op.execute(f'ALTER TABLE "{table}" NO FORCE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY')
    op.drop_table("erasure_requests")
    op.drop_table("usage_daily_rollups")
    op.drop_column("companies", "usage_quotas")
