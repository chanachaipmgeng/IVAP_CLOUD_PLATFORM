"""Add data integration endpoints and delivery queue tables.

Revision ID: 031_data_integrations
Revises: 030_session_policy
Create Date: 2026-06-01
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "031_data_integrations"
down_revision = "030_session_policy"
branch_labels = None
depends_on = None


def _has_table(table: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return table in set(insp.get_table_names())


def upgrade() -> None:
    if not _has_table("integration_endpoints"):
        op.create_table(
            "integration_endpoints",
            sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("enabled", sa.Boolean(), server_default="true", nullable=False),
            sa.Column("endpoint_url", sa.Text(), nullable=False),
            sa.Column(
                "auth_type", sa.String(length=20), server_default="none", nullable=False
            ),
            sa.Column("auth_blob", sa.Text(), nullable=True),
            sa.Column(
                "auth_config", postgresql.JSONB(astext_type=sa.Text()), nullable=True
            ),
            sa.Column(
                "custom_headers", postgresql.JSONB(astext_type=sa.Text()), nullable=True
            ),
            sa.Column(
                "event_filter", postgresql.JSONB(astext_type=sa.Text()), nullable=True
            ),
            sa.Column(
                "mapping_profile",
                postgresql.JSONB(astext_type=sa.Text()),
                nullable=True,
            ),
            sa.Column(
                "payload_mode",
                sa.String(length=40),
                server_default="canonical_v1",
                nullable=False,
            ),
            sa.Column(
                "timeout_seconds", sa.Integer(), server_default="10", nullable=False
            ),
            sa.Column("max_attempts", sa.Integer(), server_default="5", nullable=False),
            sa.Column(
                "backoff_seconds", sa.Integer(), server_default="2", nullable=False
            ),
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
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
            sa.ForeignKeyConstraint(
                ["company_id"], ["companies.id"], ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            op.f("ix_integration_endpoints_company_id"),
            "integration_endpoints",
            ["company_id"],
            unique=False,
        )

    if not _has_table("integration_deliveries"):
        op.create_table(
            "integration_deliveries",
            sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column(
                "integration_endpoint_id", postgresql.UUID(as_uuid=True), nullable=False
            ),
            sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column(
                "status", sa.String(length=20), server_default="pending", nullable=False
            ),
            sa.Column(
                "attempt_count", sa.Integer(), server_default="0", nullable=False
            ),
            sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("latency_ms", sa.Float(), nullable=True),
            sa.Column("response_status", sa.Integer(), nullable=True),
            sa.Column("response_body_snippet", sa.Text(), nullable=True),
            sa.Column("error_detail", sa.Text(), nullable=True),
            sa.Column(
                "payload_preview",
                postgresql.JSONB(astext_type=sa.Text()),
                nullable=True,
            ),
            sa.Column("idempotency_key", sa.String(length=160), nullable=True),
            sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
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
            sa.ForeignKeyConstraint(
                ["company_id"], ["companies.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(
                ["integration_endpoint_id"],
                ["integration_endpoints.id"],
                ondelete="CASCADE",
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        for col in (
            "company_id",
            "integration_endpoint_id",
            "event_id",
            "status",
            "created_at",
        ):
            op.create_index(
                op.f(f"ix_integration_deliveries_{col}"),
                "integration_deliveries",
                [col],
                unique=False,
            )


def downgrade() -> None:
    if _has_table("integration_deliveries"):
        op.drop_table("integration_deliveries")
    if _has_table("integration_endpoints"):
        op.drop_table("integration_endpoints")
