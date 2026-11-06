"""Events: convert to monthly partitioned table (RANGE on created_at)

แผน Enterprise — events เป็นตารางที่โตเร็วที่สุดในระบบ (กล้องนับร้อย × พันเหตุการณ์/วัน)
PARTITION BY RANGE (created_at) รายเดือนช่วยให้:
  * ลด index size — query บนช่วงล่าสุดสแกนแค่ partition เดือนปัจจุบัน
  * Vacuum/Reindex รวดเร็ว — ทำเฉพาะ partition เดือนเก่า
  * Drop partition เป็น constant-time (data retention)
  * Planner ทำ partition pruning อัตโนมัติเมื่อ WHERE created_at >= ...

ข้อจำกัดของ PostgreSQL partitioning:
  * Primary key ต้องรวมคอลัมน์ partition (created_at) — เปลี่ยน PK เป็น (id, created_at)
  * ต้องสร้าง index ใหม่ทั้งหมดบน partitioned table (index บน parent ขยายไปทุก partition)
  * Index บางตัวจาก migration 007 ต้องสร้างใหม่บน parent

ขั้นตอน (zero-downtime ระยะปานกลาง):
  1. Rename ``events`` → ``events_legacy``
  2. CREATE TABLE events (...) PARTITION BY RANGE (created_at) พร้อม PK = (id, created_at)
  3. สร้าง partition ย้อนหลัง 12 เดือน + ปัจจุบัน + ล่วงหน้า 3 เดือน + DEFAULT (rescue)
  4. INSERT INTO events SELECT * FROM events_legacy  (block สั้น ๆ ระหว่างคัดลอก)
  5. สร้าง indexes ใหม่บน parent (FK จากไฟล์ migration 001 + indexes จาก migration 007)
  6. DROP TABLE events_legacy

หมายเหตุ:
  * Materialized view ``events_heatmap_daily`` (migration 010) ใช้ตารางใหม่นี้
  * Background task ใน ``app.utils.events_partition_maintenance`` จะสร้าง partition เดือนถัดไป
    อัตโนมัติทุก 1 ของเดือน (กันลืม / ลด ops burden)
  * downgrade คืน events เป็น regular table (รวมข้อมูลจาก partitions กลับมา)

Revision ID: 009_events_partition
Revises: 008_events_payload_gin
Create Date: 2026-05-19
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import text

from alembic import op

revision = "009_events_partition"
down_revision = "008_events_payload_gin"
branch_labels = None
depends_on = None


def _month_start(d: date) -> date:
    return d.replace(day=1)


def _next_month_start(d: date) -> date:
    if d.month == 12:
        return d.replace(year=d.year + 1, month=1, day=1)
    return d.replace(month=d.month + 1, day=1)


def _partition_name(d: date) -> str:
    return f"events_{d.year:04d}_{d.month:02d}"


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        # SQLite (unit test) ไม่รองรับ partitioning — ข้าม (tests จะใช้ตารางเดิม)
        return

    # 1. Rename ตารางเดิม + indexes (PostgreSQL ไม่ rename index ตามตารางอัตโนมัติ
    #    ดังนั้นถ้าเราสร้าง index ชื่อเดิมบน partitioned events ใหม่ในขั้นที่ 5 จะชน)
    op.execute(text("ALTER TABLE events RENAME TO events_legacy"))
    # ระบุชื่อ index ที่อาจมีจาก migrations 001 / 007 / 008
    # (IF EXISTS เพื่อกันกรณี environment ที่ข้าม migration ระหว่างกลาง)
    for ix_name in (
        "ix_events_pipeline_id",
        "ix_events_company_id",
        "ix_events_camera_id",
        "ix_events_event_type",
        "ix_events_status",
        "ix_events_company_created_at",
        "ix_events_company_pipeline_created_at",
        "ix_events_payload_text_trgm",
        "ix_events_event_type_trgm",
        "ix_events_payload_gin",
        "ix_events_company_pending_nopipeline",
    ):
        op.execute(text(f"ALTER INDEX IF EXISTS {ix_name} RENAME TO {ix_name}_legacy"))

    # 2. สร้าง partitioned events ใหม่ (PK รวม created_at)
    op.execute(
        text(
            """
        CREATE TABLE events (
            id UUID NOT NULL DEFAULT uuid_generate_v4(),
            pipeline_id UUID NOT NULL REFERENCES pipelines(id) ON DELETE CASCADE,
            company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
            camera_id UUID REFERENCES cameras(id) ON DELETE SET NULL,
            event_type VARCHAR(50) NOT NULL,
            payload JSONB,
            payload_text TEXT GENERATED ALWAYS AS (COALESCE(CAST(payload AS TEXT), '')) STORED,
            snapshot_url TEXT,
            clip_url TEXT,
            confidence DOUBLE PRECISION,
            status VARCHAR(20) NOT NULL DEFAULT 'pending',
            handled_by UUID REFERENCES users(id) ON DELETE SET NULL,
            handled_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (id, created_at)
        ) PARTITION BY RANGE (created_at)
        """
        )
    )

    # 3. สร้าง monthly partitions ย้อนหลัง 12 เดือน + ปัจจุบัน + ล่วงหน้า 3 เดือน + DEFAULT
    today = datetime.now(UTC).date()
    cur_month = _month_start(today)
    start = cur_month
    for _ in range(12):
        prev = (start.replace(day=1) - timedelta(days=1)).replace(day=1)
        start = prev

    cur = start
    while cur <= _next_month_start(_next_month_start(_next_month_start(cur_month))):
        nxt = _next_month_start(cur)
        op.execute(
            text(
                f"CREATE TABLE IF NOT EXISTS {_partition_name(cur)} PARTITION OF events "
                f"FOR VALUES FROM ('{cur.isoformat()}') TO ('{nxt.isoformat()}')"
            )
        )
        cur = nxt

    # DEFAULT partition กันค่าหลุดช่วง (เช่น event timestamp ในอดีตจาก seed)
    op.execute(
        text("CREATE TABLE IF NOT EXISTS events_default PARTITION OF events DEFAULT")
    )

    # 4. คัดลอกข้อมูลเก่าทั้งหมด — DEFAULT partition รับเหตุการณ์ที่ไม่ตรง range
    op.execute(
        text(
            """
        INSERT INTO events (
            id, pipeline_id, company_id, camera_id, event_type, payload,
            snapshot_url, clip_url, confidence, status, handled_by, handled_at,
            created_at, updated_at
        )
        SELECT
            id, pipeline_id, company_id, camera_id, event_type, payload,
            snapshot_url, clip_url, confidence, status, handled_by, handled_at,
            created_at, updated_at
        FROM events_legacy
        """
        )
    )

    # 5. สร้าง indexes บน parent (PG จะขยายไปทุก partition)
    op.execute(text("CREATE INDEX ix_events_pipeline_id ON events (pipeline_id)"))
    op.execute(text("CREATE INDEX ix_events_company_id ON events (company_id)"))
    op.execute(text("CREATE INDEX ix_events_camera_id ON events (camera_id)"))
    op.execute(text("CREATE INDEX ix_events_event_type ON events (event_type)"))
    op.execute(text("CREATE INDEX ix_events_status ON events (status)"))
    op.execute(
        text(
            "CREATE INDEX ix_events_company_created_at ON events (company_id, created_at DESC)"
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
            "CREATE INDEX ix_events_payload_gin ON events USING gin (payload jsonb_path_ops)"
        )
    )
    # partial index ของ migration 007 — สร้างใหม่บน partitioned parent
    op.execute(
        text(
            "CREATE INDEX ix_events_company_pending_nopipeline "
            "ON events (company_id) "
            "WHERE status = 'pending' AND event_type NOT LIKE 'PIPELINE%'"
        )
    )

    # 6. ทิ้ง legacy table (CASCADE เพื่อรองรับ stale indexes ที่ rename ตามไปด้วย)
    op.execute(text("DROP TABLE events_legacy CASCADE"))


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    # คืน events เป็น regular table (รวมข้อมูลจากทุก partition)
    op.execute(text("ALTER TABLE events RENAME TO events_partitioned"))

    op.execute(
        text(
            """
        CREATE TABLE events (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            pipeline_id UUID NOT NULL REFERENCES pipelines(id) ON DELETE CASCADE,
            company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
            camera_id UUID REFERENCES cameras(id) ON DELETE SET NULL,
            event_type VARCHAR(50) NOT NULL,
            payload JSONB,
            payload_text TEXT GENERATED ALWAYS AS (COALESCE(CAST(payload AS TEXT), '')) STORED,
            snapshot_url TEXT,
            clip_url TEXT,
            confidence DOUBLE PRECISION,
            status VARCHAR(20) NOT NULL DEFAULT 'pending',
            handled_by UUID REFERENCES users(id) ON DELETE SET NULL,
            handled_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
        )
    )

    op.execute(
        text(
            """
        INSERT INTO events (
            id, pipeline_id, company_id, camera_id, event_type, payload,
            snapshot_url, clip_url, confidence, status, handled_by, handled_at,
            created_at, updated_at
        )
        SELECT
            id, pipeline_id, company_id, camera_id, event_type, payload,
            snapshot_url, clip_url, confidence, status, handled_by, handled_at,
            created_at, updated_at
        FROM events_partitioned
        """
        )
    )

    # คืน indexes ที่ migrations 001 / 007 / 008 เคยมี
    op.execute(text("CREATE INDEX ix_events_pipeline_id ON events (pipeline_id)"))
    op.execute(text("CREATE INDEX ix_events_company_id ON events (company_id)"))
    op.execute(text("CREATE INDEX ix_events_camera_id ON events (camera_id)"))
    op.execute(text("CREATE INDEX ix_events_event_type ON events (event_type)"))
    op.execute(text("CREATE INDEX ix_events_status ON events (status)"))
    op.execute(
        text(
            "CREATE INDEX ix_events_company_created_at ON events (company_id, created_at DESC)"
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
            "CREATE INDEX ix_events_payload_text_trgm ON events USING gin (payload_text gin_trgm_ops)"
        )
    )
    op.execute(
        text(
            "CREATE INDEX ix_events_event_type_trgm ON events USING gin (event_type gin_trgm_ops)"
        )
    )
    op.execute(
        text(
            "CREATE INDEX ix_events_payload_gin ON events USING gin (payload jsonb_path_ops)"
        )
    )
    op.execute(
        text(
            "CREATE INDEX ix_events_company_pending_nopipeline ON events (company_id) "
            "WHERE status = 'pending' AND event_type NOT LIKE 'PIPELINE%'"
        )
    )

    op.execute(text("DROP TABLE events_partitioned CASCADE"))
