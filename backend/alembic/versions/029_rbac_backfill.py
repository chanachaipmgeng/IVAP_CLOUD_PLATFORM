"""RBAC backfill marker — data backfill via ``python -m scripts.backfill_rbac``.

Revision ID: 029_rbac_backfill
Revises: 028_enterprise_governance
Create Date: 2026-05-31
"""

from alembic import op

revision = "029_rbac_backfill"
down_revision = "028_enterprise_governance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Schema unchanged — run ``python -m scripts.backfill_rbac`` (or API login sync)
    # after deploy to populate user_role_assignments on legacy databases.
    pass


def downgrade() -> None:
    pass
