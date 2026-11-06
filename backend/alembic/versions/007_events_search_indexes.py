"""Events: payload_text generated column + list/search indexes (pg_trgm)

Revision ID: 007_events_search
Revises: 006_events_camera
Create Date: 2026-04-19
"""

import sqlalchemy as sa
from sqlalchemy import text

from alembic import op

revision = "007_events_search"
down_revision = "006_events_camera"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(text('CREATE EXTENSION IF NOT EXISTS "pg_trgm"'))

    op.add_column(
        "events",
        sa.Column(
            "payload_text",
            sa.Text(),
            sa.Computed("coalesce(CAST(payload AS TEXT), '')", persisted=True),
        ),
    )

    op.execute(
        text(
            "CREATE INDEX ix_events_company_created_at ON events "
            "(company_id, created_at DESC)"
        )
    )
    op.execute(
        text(
            "CREATE INDEX ix_events_company_pipeline_created_at ON events "
            "(company_id, pipeline_id, created_at DESC)"
        )
    )

    op.execute(
        text(
            "CREATE INDEX ix_events_payload_text_trgm ON events "
            "USING gin (payload_text gin_trgm_ops)"
        )
    )
    op.execute(
        text(
            "CREATE INDEX ix_events_event_type_trgm ON events "
            "USING gin (event_type gin_trgm_ops)"
        )
    )

    op.execute(
        text(
            "CREATE INDEX ix_events_company_pending_nopipeline "
            "ON events (company_id) "
            "WHERE status = 'pending' AND event_type NOT LIKE 'PIPELINE%'"
        )
    )


def downgrade() -> None:
    op.execute(text("DROP INDEX IF EXISTS ix_events_company_pending_nopipeline"))
    op.execute(text("DROP INDEX IF EXISTS ix_events_event_type_trgm"))
    op.execute(text("DROP INDEX IF EXISTS ix_events_payload_text_trgm"))
    op.execute(text("DROP INDEX IF EXISTS ix_events_company_pipeline_created_at"))
    op.execute(text("DROP INDEX IF EXISTS ix_events_company_created_at"))
    op.drop_column("events", "payload_text")
