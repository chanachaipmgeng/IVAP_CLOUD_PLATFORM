"""Per-tenant security policy (MFA enrollment requirements).

Holds ``{"mfa_required_roles": ["company_admin", ...]}``. Kept in its own JSONB
column rather than folded into ``session_policy`` because it governs *who may
hold a session at all*, not how long one lasts — and because the settings UI
edits the two independently.

The platform floor (``MFA_REQUIRED_ROLES`` env) is deliberately NOT copied into
this column: it is re-applied at read time, so raising the floor covers every
existing tenant with no backfill. See app/services/mfa_policy_service.py.

Revision ID: 043_company_security_policy
Revises: 042_tenant_rls
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "043_company_security_policy"
down_revision = "042_tenant_rls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "company_settings",
        sa.Column(
            "security_policy", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
    )


def downgrade() -> None:
    op.drop_column("company_settings", "security_policy")
