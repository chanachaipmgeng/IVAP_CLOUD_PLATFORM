"""Add ivfflat ANN index on users.face_embedding (pgvector cosine).

Revision ID: 045_face_embedding_ivfflat
Revises: 044_geo_coordinates

ADR-0003 claimed this index; migration 001 only created the Vector column.
Face matcher orders by ``face_embedding <=> query`` (cosine distance) — use
``vector_cosine_ops``. ``lists=100`` suits ~10k–100k enrolled faces; rebuild
with a higher lists value when enrollments grow past that (see docs/perf-capacity-p2.md).
"""

from alembic import op

revision = "045_face_embedding_ivfflat"
down_revision = "044_geo_coordinates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # IF NOT EXISTS keeps re-runs / partial deploys safe. Not CONCURRENTLY —
    # Alembic runs inside a transaction; use CONCURRENTLY out-of-band for large
    # live tables (docs/perf-capacity-p2.md).
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_users_face_embedding_ivfflat
        ON users
        USING ivfflat (face_embedding vector_cosine_ops)
        WITH (lists = 100)
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_users_face_embedding_ivfflat")
