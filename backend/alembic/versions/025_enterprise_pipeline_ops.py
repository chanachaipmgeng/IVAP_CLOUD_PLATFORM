"""Enterprise P2 — pipeline name, company_id, ops fields, run log.

Revision ID: 025_enterprise_pipeline_ops
Revises: 024_enterprise_tenant_quotas
Create Date: 2026-05-31
"""

import sqlalchemy as sa
from sqlalchemy import inspect, text
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision = "025_enterprise_pipeline_ops"
down_revision = "024_enterprise_tenant_quotas"
branch_labels = None
depends_on = None


def _has_column(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = inspect(bind)
    return any(c["name"] == column for c in insp.get_columns(table))


def _has_table(table: str) -> bool:
    bind = op.get_bind()
    insp = inspect(bind)
    return table in insp.get_table_names()


def upgrade() -> None:
    if not _has_column("pipelines", "company_id"):
        op.add_column(
            "pipelines",
            sa.Column("company_id", UUID(as_uuid=True), nullable=True),
        )
        op.execute(
            text(
                """
                UPDATE pipelines p
                SET company_id = c.company_id
                FROM cameras c
                WHERE p.camera_id = c.id AND p.company_id IS NULL
                """
            )
        )
        op.create_foreign_key(
            "fk_pipelines_company_id",
            "pipelines",
            "companies",
            ["company_id"],
            ["id"],
            ondelete="CASCADE",
        )
        op.create_index("ix_pipelines_company_id", "pipelines", ["company_id"])
        op.alter_column("pipelines", "company_id", nullable=False)

    for col, col_type in (
        ("name", sa.String(length=255)),
        ("last_error_message", sa.Text()),
        ("last_error_at", sa.DateTime(timezone=True)),
        ("last_started_at", sa.DateTime(timezone=True)),
        ("last_stopped_at", sa.DateTime(timezone=True)),
        ("config_hash", sa.String(length=64)),
    ):
        if not _has_column("pipelines", col):
            op.add_column("pipelines", sa.Column(col, col_type, nullable=True))

    if not _has_column("pipelines", "started_by_user_id"):
        op.add_column(
            "pipelines",
            sa.Column("started_by_user_id", UUID(as_uuid=True), nullable=True),
        )
        op.create_foreign_key(
            "fk_pipelines_started_by_user_id",
            "pipelines",
            "users",
            ["started_by_user_id"],
            ["id"],
            ondelete="SET NULL",
        )

    if not _has_column("pipelines", "active_ai_model_version_id"):
        op.add_column(
            "pipelines",
            sa.Column("active_ai_model_version_id", UUID(as_uuid=True), nullable=True),
        )
        op.create_foreign_key(
            "fk_pipelines_active_ai_model_version_id",
            "pipelines",
            "ai_model_versions",
            ["active_ai_model_version_id"],
            ["id"],
            ondelete="SET NULL",
        )

    if not _has_table("pipeline_run_log"):
        op.create_table(
            "pipeline_run_log",
            sa.Column("id", UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "pipeline_id",
                UUID(as_uuid=True),
                sa.ForeignKey("pipelines.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "company_id",
                UUID(as_uuid=True),
                sa.ForeignKey("companies.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("action", sa.String(length=20), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False),
            sa.Column(
                "user_id",
                UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("worker_id", sa.String(length=64), nullable=True),
            sa.Column(
                "ai_model_version_id",
                UUID(as_uuid=True),
                sa.ForeignKey("ai_model_versions.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("detail", JSONB(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
        )
        op.create_index(
            "ix_pipeline_run_log_pipeline_id",
            "pipeline_run_log",
            ["pipeline_id"],
        )
        op.create_index(
            "ix_pipeline_run_log_company_id",
            "pipeline_run_log",
            ["company_id"],
        )
        op.create_index(
            "ix_pipeline_run_log_created_at",
            "pipeline_run_log",
            ["created_at"],
        )


def downgrade() -> None:
    if _has_table("pipeline_run_log"):
        op.drop_index("ix_pipeline_run_log_created_at", table_name="pipeline_run_log")
        op.drop_index("ix_pipeline_run_log_company_id", table_name="pipeline_run_log")
        op.drop_index("ix_pipeline_run_log_pipeline_id", table_name="pipeline_run_log")
        op.drop_table("pipeline_run_log")

    if _has_column("pipelines", "active_ai_model_version_id"):
        op.drop_constraint(
            "fk_pipelines_active_ai_model_version_id", "pipelines", type_="foreignkey"
        )
        op.drop_column("pipelines", "active_ai_model_version_id")
    if _has_column("pipelines", "started_by_user_id"):
        op.drop_constraint(
            "fk_pipelines_started_by_user_id", "pipelines", type_="foreignkey"
        )
        op.drop_column("pipelines", "started_by_user_id")
    for col in (
        "config_hash",
        "last_stopped_at",
        "last_started_at",
        "last_error_at",
        "last_error_message",
        "name",
    ):
        if _has_column("pipelines", col):
            op.drop_column("pipelines", col)
    if _has_column("pipelines", "company_id"):
        op.drop_index("ix_pipelines_company_id", table_name="pipelines")
        op.drop_constraint("fk_pipelines_company_id", "pipelines", type_="foreignkey")
        op.drop_column("pipelines", "company_id")
