"""Enterprise P1 — tenant plan tiers, quotas, retention_policy.

Revision ID: 024_enterprise_tenant_quotas
Revises: 023_cameras_preview_image
Create Date: 2026-05-31
"""

import sqlalchemy as sa
from sqlalchemy import inspect
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "024_enterprise_tenant_quotas"
down_revision = "023_cameras_preview_image"
branch_labels = None
depends_on = None


def _has_column(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = inspect(bind)
    return any(c["name"] == column for c in insp.get_columns(table))


def upgrade() -> None:
    if not _has_column("companies", "plan_tier"):
        op.add_column(
            "companies",
            sa.Column(
                "plan_tier",
                sa.String(length=32),
                nullable=False,
                server_default="standard",
            ),
        )
    if not _has_column("companies", "max_cameras"):
        op.add_column(
            "companies", sa.Column("max_cameras", sa.Integer(), nullable=True)
        )
    if not _has_column("companies", "max_pipelines"):
        op.add_column(
            "companies", sa.Column("max_pipelines", sa.Integer(), nullable=True)
        )
    if not _has_column("companies", "max_concurrent_running_pipelines"):
        op.add_column(
            "companies",
            sa.Column(
                "max_concurrent_running_pipelines",
                sa.Integer(),
                nullable=False,
                server_default="10",
            ),
        )
    if not _has_column("companies", "max_storage_bytes"):
        op.add_column(
            "companies", sa.Column("max_storage_bytes", sa.BigInteger(), nullable=True)
        )
    if not _has_column("companies", "default_timezone"):
        op.add_column(
            "companies",
            sa.Column(
                "default_timezone",
                sa.String(length=64),
                nullable=False,
                server_default="Asia/Bangkok",
            ),
        )
    if not _has_column("companies", "feature_overrides"):
        op.add_column(
            "companies", sa.Column("feature_overrides", JSONB(), nullable=True)
        )

    if not _has_column("company_settings", "retention_policy"):
        op.add_column(
            "company_settings", sa.Column("retention_policy", JSONB(), nullable=True)
        )


def downgrade() -> None:
    if _has_column("company_settings", "retention_policy"):
        op.drop_column("company_settings", "retention_policy")
    for col in (
        "feature_overrides",
        "default_timezone",
        "max_storage_bytes",
        "max_concurrent_running_pipelines",
        "max_pipelines",
        "max_cameras",
        "plan_tier",
    ):
        if _has_column("companies", col):
            op.drop_column("companies", col)
