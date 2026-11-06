"""Add TOTP MFA columns to users.

``mfa_secret`` is written at setup time; ``mfa_enabled`` flips to true only
after the user verifies a first code, and login then requires a valid TOTP.

Revision ID: 041_user_mfa_totp
Revises: 040_company_sound_registry
"""

import sqlalchemy as sa

from alembic import op

revision = "041_user_mfa_totp"
down_revision = "040_company_sound_registry"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("mfa_secret", sa.String(length=64), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "mfa_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "mfa_enabled")
    op.drop_column("users", "mfa_secret")
