"""Make audit_logs append-only via a DB trigger (Phase D4).

UPDATE/DELETE on audit_logs are rejected at the database level so audit history
can't be tampered with — even by a compromised app or a stray query. The table
is only ever INSERTed into by audit_service, so this is non-breaking. To purge
under a retention policy, a superuser must disable the trigger explicitly.

Revision ID: 038_audit_logs_immutable
Revises: 037_company_profile
"""

from alembic import op


revision = "038_audit_logs_immutable"
down_revision = "037_company_profile"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION ivap_block_audit_log_mutation()
        RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'audit_logs is append-only; % is not permitted', TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER audit_logs_block_update
            BEFORE UPDATE ON audit_logs
            FOR EACH ROW EXECUTE FUNCTION ivap_block_audit_log_mutation();
        """
    )
    op.execute(
        """
        CREATE TRIGGER audit_logs_block_delete
            BEFORE DELETE ON audit_logs
            FOR EACH ROW EXECUTE FUNCTION ivap_block_audit_log_mutation();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS audit_logs_block_update ON audit_logs;")
    op.execute("DROP TRIGGER IF EXISTS audit_logs_block_delete ON audit_logs;")
    op.execute("DROP FUNCTION IF EXISTS ivap_block_audit_log_mutation();")
