"""Enterprise P5 — RBAC, SSO, exports, saved views, worker_nodes.

Revision ID: 028_enterprise_governance
Revises: 027_enterprise_event_trace
Create Date: 2026-05-31
"""

import sqlalchemy as sa
from sqlalchemy import inspect
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision = "028_enterprise_governance"
down_revision = "027_enterprise_event_trace"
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
    if not _has_table("roles"):
        op.create_table(
            "roles",
            sa.Column("id", UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "company_id",
                UUID(as_uuid=True),
                sa.ForeignKey("companies.id", ondelete="CASCADE"),
                nullable=True,
            ),
            sa.Column("code", sa.String(length=50), nullable=False),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column(
                "is_system",
                sa.Boolean(),
                nullable=False,
                server_default="false",
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.UniqueConstraint("company_id", "code", name="uix_roles_company_code"),
        )
        op.create_index("ix_roles_company_id", "roles", ["company_id"])

    if not _has_table("role_permissions"):
        op.create_table(
            "role_permissions",
            sa.Column("id", UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "role_id",
                UUID(as_uuid=True),
                sa.ForeignKey("roles.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("permission", sa.String(length=100), nullable=False),
            sa.UniqueConstraint(
                "role_id", "permission", name="uix_role_permissions_role_perm"
            ),
        )
        op.create_index("ix_role_permissions_role_id", "role_permissions", ["role_id"])

    if not _has_table("user_role_assignments"):
        op.create_table(
            "user_role_assignments",
            sa.Column("id", UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "user_id",
                UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "role_id",
                UUID(as_uuid=True),
                sa.ForeignKey("roles.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "company_id",
                UUID(as_uuid=True),
                sa.ForeignKey("companies.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "assigned_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.UniqueConstraint(
                "user_id",
                "role_id",
                "company_id",
                name="uix_user_role_assignments",
            ),
        )
        op.create_index(
            "ix_user_role_assignments_user_id",
            "user_role_assignments",
            ["user_id"],
        )
        op.create_index(
            "ix_user_role_assignments_company_id",
            "user_role_assignments",
            ["company_id"],
        )

    if not _has_table("sso_providers"):
        op.create_table(
            "sso_providers",
            sa.Column("id", UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "company_id",
                UUID(as_uuid=True),
                sa.ForeignKey("companies.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("provider_type", sa.String(length=32), nullable=False),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("config", JSONB(), nullable=False, server_default="{}"),
            sa.Column(
                "is_active",
                sa.Boolean(),
                nullable=False,
                server_default="false",
            ),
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
        op.create_index("ix_sso_providers_company_id", "sso_providers", ["company_id"])

    if not _has_table("data_export_jobs"):
        op.create_table(
            "data_export_jobs",
            sa.Column("id", UUID(as_uuid=True), primary_key=True),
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
            sa.Column("export_type", sa.String(length=50), nullable=False),
            sa.Column(
                "status",
                sa.String(length=20),
                nullable=False,
                server_default="pending",
            ),
            sa.Column("filter", JSONB(), nullable=True),
            sa.Column("file_path", sa.Text(), nullable=True),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
        )
        op.create_index(
            "ix_data_export_jobs_company_id",
            "data_export_jobs",
            ["company_id"],
        )

    if not _has_table("saved_views"):
        op.create_table(
            "saved_views",
            sa.Column("id", UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "company_id",
                UUID(as_uuid=True),
                sa.ForeignKey("companies.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "user_id",
                UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("page_key", sa.String(length=64), nullable=False),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("filters", JSONB(), nullable=False, server_default="{}"),
            sa.Column(
                "is_shared",
                sa.Boolean(),
                nullable=False,
                server_default="false",
            ),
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
        op.create_index("ix_saved_views_company_id", "saved_views", ["company_id"])
        op.create_index("ix_saved_views_user_id", "saved_views", ["user_id"])

    if not _has_table("worker_nodes"):
        op.create_table(
            "worker_nodes",
            sa.Column("id", UUID(as_uuid=True), primary_key=True),
            sa.Column("worker_id", sa.String(length=64), nullable=False, unique=True),
            sa.Column("hostname", sa.String(length=255), nullable=True),
            sa.Column(
                "worker_type",
                sa.String(length=32),
                nullable=False,
                server_default="inference",
            ),
            sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("metadata", JSONB(), nullable=True),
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

    if not _has_column("audit_logs", "request_id"):
        op.add_column(
            "audit_logs",
            sa.Column("request_id", sa.String(length=64), nullable=True),
        )
        op.create_index("ix_audit_logs_request_id", "audit_logs", ["request_id"])
    if not _has_column("audit_logs", "before_state"):
        op.add_column("audit_logs", sa.Column("before_state", JSONB(), nullable=True))
    if not _has_column("audit_logs", "after_state"):
        op.add_column("audit_logs", sa.Column("after_state", JSONB(), nullable=True))


def downgrade() -> None:
    if _has_column("audit_logs", "after_state"):
        op.drop_column("audit_logs", "after_state")
    if _has_column("audit_logs", "before_state"):
        op.drop_column("audit_logs", "before_state")
    if _has_column("audit_logs", "request_id"):
        op.drop_index("ix_audit_logs_request_id", table_name="audit_logs")
        op.drop_column("audit_logs", "request_id")
    for table in (
        "worker_nodes",
        "saved_views",
        "data_export_jobs",
        "sso_providers",
        "user_role_assignments",
        "role_permissions",
        "roles",
    ):
        if _has_table(table):
            op.drop_table(table)
