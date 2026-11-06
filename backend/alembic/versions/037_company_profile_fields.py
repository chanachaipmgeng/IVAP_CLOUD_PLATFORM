"""Tenant company profile: logo, legal name, contacts, locale.

Revision ID: 037_company_profile
Revises: 036_integration_media_delivery
Create Date: 2026-06-02
"""

import sqlalchemy as sa

from alembic import op

revision = "037_company_profile"
down_revision = "036_integration_media_delivery"
branch_labels = None
depends_on = None


def _has_column(table: str, column: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return column in {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    if not _has_column("companies", "logo_url"):
        op.add_column("companies", sa.Column("logo_url", sa.Text(), nullable=True))
    if not _has_column("companies", "legal_name"):
        op.add_column(
            "companies",
            sa.Column("legal_name", sa.String(length=255), nullable=True),
        )
    if not _has_column("companies", "contact_email"):
        op.add_column(
            "companies",
            sa.Column("contact_email", sa.String(length=320), nullable=True),
        )
    if not _has_column("companies", "contact_phone"):
        op.add_column(
            "companies",
            sa.Column("contact_phone", sa.String(length=64), nullable=True),
        )
    if not _has_column("companies", "locale"):
        op.add_column(
            "companies",
            sa.Column(
                "locale",
                sa.String(length=16),
                nullable=False,
                server_default="th",
            ),
        )


def downgrade() -> None:
    for col in ("locale", "contact_phone", "contact_email", "legal_name", "logo_url"):
        if _has_column("companies", col):
            op.drop_column("companies", col)
