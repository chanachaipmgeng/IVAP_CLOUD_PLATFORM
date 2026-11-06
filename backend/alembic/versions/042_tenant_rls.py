"""Row-Level Security on every tenant-scoped table (defense-in-depth).

The API sets ``app.current_company_id`` (transaction-local GUC) for
authenticated tenant requests — see ``get_current_user``. With these policies,
any query that misses a ``company_id`` filter is still constrained by Postgres
itself. A row passes when:

* it is platform-level (``company_id IS NULL``), or
* no tenant context is set — background workers, migrations, seeds and
  platform-superadmin requests never set the GUC, so they see everything, or
* its ``company_id`` matches the tenant context.

``FORCE`` is required because the app connects as the table owner (owners
bypass plain RLS). Partitions (events_*) are skipped: queries go through the
partitioned parent, whose policy applies.

NOTE: new tenant tables added after this migration get a policy only when this
logic is re-run — add the same policy in their own migration (see
docs/ความปลอดภัยและการปฏิบัติการ.md § RLS).

Revision ID: 042_tenant_rls
Revises: 041_user_mfa_totp
"""

import sqlalchemy as sa

from alembic import op

revision = "042_tenant_rls"
down_revision = "041_user_mfa_totp"
branch_labels = None
depends_on = None

POLICY_NAME = "ivap_tenant_isolation"

TENANT_PREDICATE = (
    "company_id IS NULL "
    "OR NULLIF(current_setting('app.current_company_id', true), '') IS NULL "
    "OR company_id = NULLIF(current_setting('app.current_company_id', true), '')::uuid"
)


def _tenant_tables() -> list[str]:
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            """
            SELECT DISTINCT c.relname
            FROM pg_attribute a
            JOIN pg_class c ON c.oid = a.attrelid
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE a.attname = 'company_id'
              AND NOT a.attisdropped
              AND n.nspname = 'public'
              AND c.relkind IN ('r', 'p')
              AND NOT c.relispartition
            ORDER BY 1
            """
        )
    )
    return [r[0] for r in rows]


def upgrade() -> None:
    for table in _tenant_tables():
        op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY')
        op.execute(f'DROP POLICY IF EXISTS {POLICY_NAME} ON "{table}"')
        op.execute(
            f'CREATE POLICY {POLICY_NAME} ON "{table}" '
            f"AS PERMISSIVE FOR ALL "
            f"USING ({TENANT_PREDICATE}) "
            f"WITH CHECK ({TENANT_PREDICATE})"
        )


def downgrade() -> None:
    for table in _tenant_tables():
        op.execute(f'DROP POLICY IF EXISTS {POLICY_NAME} ON "{table}"')
        op.execute(f'ALTER TABLE "{table}" NO FORCE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY')
