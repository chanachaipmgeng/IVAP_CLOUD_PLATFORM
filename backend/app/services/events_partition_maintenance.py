"""Maintenance background task — auto-create monthly partition ของ ``events``.

Migration 009 แปลง events เป็น partitioned table โดย RANGE บน ``created_at``
รายเดือน. หากระบบไม่มี partition ของเดือนถัดไป INSERT ที่เกินช่วงจะเข้า
``events_default`` (catch-all) — ทำงานได้แต่เสียประโยชน์ของ partition pruning.

Task นี้:
  * เช็คทุก ๆ ``EVENTS_PARTITION_CHECK_INTERVAL_SECONDS`` (default 6 ชั่วโมง)
  * สร้าง partition ของเดือนปัจจุบัน + ล่วงหน้า ``EVENTS_PARTITION_LOOKAHEAD_MONTHS``
    เดือน (default 3) หากยังไม่มี
  * ใช้ ``CREATE TABLE IF NOT EXISTS … PARTITION OF events …`` (idempotent)

ปิดได้ด้วย env ``ENABLE_EVENTS_PARTITION_MAINTENANCE=0`` (เช่น ในเทสหรือเมื่อ
ใช้ฐานข้อมูล SQLite).
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import UTC, date, datetime

from sqlalchemy import text

from app.db.session import AsyncSessionLocal

logger = logging.getLogger(__name__)

CHECK_INTERVAL_SECONDS = int(
    os.environ.get("EVENTS_PARTITION_CHECK_INTERVAL_SECONDS", str(6 * 60 * 60))
)
LOOKAHEAD_MONTHS = max(1, int(os.environ.get("EVENTS_PARTITION_LOOKAHEAD_MONTHS", "3")))


def _month_start(d: date) -> date:
    return d.replace(day=1)


def _next_month_start(d: date) -> date:
    if d.month == 12:
        return d.replace(year=d.year + 1, month=1, day=1)
    return d.replace(month=d.month + 1, day=1)


def _partition_name(d: date) -> str:
    return f"events_{d.year:04d}_{d.month:02d}"


async def _ensure_monthly_partitions() -> int:
    """สร้าง partition ของเดือนปัจจุบัน + ล่วงหน้า ``LOOKAHEAD_MONTHS`` เดือน ถ้ายังไม่มี.

    คืนจำนวน partition ที่สร้างจริง (ใช้สำหรับ log/monitoring).
    """
    created = 0
    today = datetime.now(UTC).date()
    cur = _month_start(today)

    async with AsyncSessionLocal() as db:
        bind = await db.connection()
        if bind.dialect.name != "postgresql":
            return 0
        # ตรวจว่า events เป็น partitioned table จริง — ถ้า migration ยังไม่ run จะข้าม
        check = await db.execute(
            text(
                "SELECT 1 FROM pg_partitioned_table p "
                "JOIN pg_class c ON c.oid = p.partrelid "
                "WHERE c.relname = 'events'"
            )
        )
        if check.scalar() is None:
            logger.debug("events is not partitioned — skip maintenance")
            return 0

        for i in range(LOOKAHEAD_MONTHS + 1):
            start = cur
            for _ in range(i):
                start = _next_month_start(start)
            end = _next_month_start(start)
            name = _partition_name(start)

            exists = (
                await db.execute(
                    text("SELECT 1 FROM pg_class WHERE relname = :n"), {"n": name}
                )
            ).scalar()
            if exists is not None:
                continue

            sql = (
                f"CREATE TABLE IF NOT EXISTS {name} PARTITION OF events "
                f"FOR VALUES FROM ('{start.isoformat()}') TO ('{end.isoformat()}')"
            )
            await db.execute(text(sql))
            await db.commit()
            created += 1
            logger.info("created events partition %s [%s, %s)", name, start, end)

    return created


async def _maintenance_loop() -> None:
    logger.info(
        "events partition maintenance started (interval=%ds, lookahead=%dm)",
        CHECK_INTERVAL_SECONDS,
        LOOKAHEAD_MONTHS,
    )
    while True:
        try:
            await _ensure_monthly_partitions()
        except asyncio.CancelledError:
            logger.info("events partition maintenance cancelled")
            raise
        except Exception:
            logger.exception("events partition maintenance error")
        try:
            await asyncio.sleep(CHECK_INTERVAL_SECONDS)
        except asyncio.CancelledError:
            logger.info("events partition maintenance cancelled (during sleep)")
            raise


async def start_events_partition_maintenance() -> asyncio.Task:
    if os.environ.get("ENABLE_EVENTS_PARTITION_MAINTENANCE", "1") == "0":

        async def _noop() -> None:
            # Park forever (cancellable) so the supervisor's task set stays stable.
            await asyncio.Event().wait()

        return asyncio.create_task(
            _noop(), name="events-partition-maintenance-disabled"
        )
    return asyncio.create_task(_maintenance_loop(), name="events-partition-maintenance")
