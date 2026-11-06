"""Add sound_registry JSONB column to company_settings.

Holds the tenant-wide event-sound registry: a default alert sound plus
per-event-type sound overrides, shared across all users of the company.

Revision ID: 040_company_sound_registry
Revises: 039_user_ui_preferences
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "040_company_sound_registry"
down_revision = "039_user_ui_preferences"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "company_settings",
        sa.Column("sound_registry", postgresql.JSONB, nullable=True),
    )


def downgrade() -> None:
    op.drop_column("company_settings", "sound_registry")
