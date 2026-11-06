"""Spatial analytics: materialized view ``events_heatmap_daily``

Pre-aggregate detection centroids ลงในกริด NxN ต่อ (company, camera, day)
เพื่อให้ heatmap query ช่วงยาว (เดือน / quarter) ไม่ต้องสแกน
``jsonb_array_elements`` ทุก request.

โครงสร้างผลรวม:
  * GRID = 20 (สอดคล้องกับ ``spatial_analytics_service.GRID_SIZE``)
  * คอลัมน์: company_id, camera_id, day (date), col (0–19), row_idx (0–19), cnt
  * UNIQUE index บน (company_id, camera_id, day, col, row_idx) → ใช้
    ``REFRESH MATERIALIZED VIEW CONCURRENTLY`` ได้ (ไม่ล็อกอ่าน)

หมายเหตุ:
  * Service ฝั่ง API จะเลือก path: ช่วง ≤ 24 ชั่วโมง → on-the-fly,
    ช่วง > 24 ชั่วโมง → ดึงจาก MV (รวดเร็ว ~100×)
  * Refresh แบบ async ผ่าน background task
    ``app.services.heatmap_mv_refresh`` (ค่าเริ่ม 5 นาที)

Revision ID: 010_events_heatmap_mv
Revises: 009_events_partition
Create Date: 2026-05-19
"""

from sqlalchemy import text

from alembic import op

revision = "010_events_heatmap_mv"
down_revision = "009_events_partition"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute(
        text(
            """
        CREATE MATERIALIZED VIEW events_heatmap_daily AS
        WITH det AS (
            SELECT
                e.company_id,
                e.camera_id,
                (e.created_at AT TIME ZONE 'UTC')::date AS day,
                jsonb_array_elements(e.payload->'detections') AS d
            FROM events e
            WHERE e.payload IS NOT NULL
              AND e.payload->'detections' IS NOT NULL
        ),
        centroids AS (
            SELECT
                company_id,
                camera_id,
                day,
                (((d->>'bbox')::jsonb->>0)::float + ((d->>'bbox')::jsonb->>2)::float) / 2.0 AS cx,
                (((d->>'bbox')::jsonb->>1)::float + ((d->>'bbox')::jsonb->>3)::float) / 2.0 AS cy
            FROM det
            WHERE d->'bbox' IS NOT NULL
              AND jsonb_array_length(d->'bbox') >= 4
        ),
        grid_cells AS (
            SELECT
                company_id,
                camera_id,
                day,
                LEAST(FLOOR(cx * 20)::int, 19) AS col,
                LEAST(FLOOR(cy * 20)::int, 19) AS row_idx,
                COUNT(*) AS cnt
            FROM centroids
            WHERE cx >= 0 AND cx <= 1 AND cy >= 0 AND cy <= 1
            GROUP BY company_id, camera_id, day, col, row_idx
        )
        SELECT * FROM grid_cells
        """
        )
    )

    # Unique index — รองรับ REFRESH MATERIALIZED VIEW CONCURRENTLY
    op.execute(
        text(
            "CREATE UNIQUE INDEX ix_heatmap_daily_unique "
            "ON events_heatmap_daily (company_id, camera_id, day, col, row_idx)"
        )
    )
    # Lookup index ตามตัวกรองหลัก
    op.execute(
        text(
            "CREATE INDEX ix_heatmap_daily_company_day "
            "ON events_heatmap_daily (company_id, day DESC)"
        )
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute(text("DROP MATERIALIZED VIEW IF EXISTS events_heatmap_daily"))
