"""Background task — refresh ``events_heatmap_daily`` materialized view เป็นระยะ.

Migration 010 สร้าง MV นี้ด้วย unique index ที่ครอบทุก dimension
(``company_id, camera_id, day, col, row_idx``) เพื่อให้ใช้
``REFRESH MATERIALIZED VIEW CONCURRENTLY`` ได้ (อ่านได้ตลอดระหว่าง refresh).

ปิดได้ด้วย env ``ENABLE_HEATMAP_MV_REFRESH=0``.
ปรับช่วงเวลาด้วย ``HEATMAP_MV_REFRESH_INTERVAL_SECONDS`` (default 300 = 5 นาที).
"""

from __future__ import annotations

import asyncio
import logging
import os

from sqlalchemy import text

from app.db.session import AsyncSessionLocal

logger = logging.getLogger(__name__)

REFRESH_INTERVAL_SECONDS = int(
    os.environ.get("HEATMAP_MV_REFRESH_INTERVAL_SECONDS", "300")
)


async def _refresh_once() -> None:
    async with AsyncSessionLocal() as db:
        conn = await db.connection()
        if conn.dialect.name != "postgresql":
            return
        exists = (
            await db.execute(
                text(
                    "SELECT 1 FROM pg_matviews WHERE matviewname = 'events_heatmap_daily'"
                )
            )
        ).scalar()
        if exists is None:
            logger.debug("events_heatmap_daily not present — skip refresh")
            return
        try:
            await db.execute(
                text("REFRESH MATERIALIZED VIEW CONCURRENTLY events_heatmap_daily")
            )
            await db.commit()
            logger.debug("events_heatmap_daily refreshed (CONCURRENTLY)")
        except Exception:
            # `REFRESH … CONCURRENTLY` ต้องการให้ MV ถูก populated อย่างน้อยครั้งหนึ่งก่อน
            await db.rollback()
            try:
                await db.execute(text("REFRESH MATERIALIZED VIEW events_heatmap_daily"))
                await db.commit()
                logger.info("events_heatmap_daily refreshed (non-concurrent fallback)")
            except Exception:
                logger.exception("events_heatmap_daily refresh failed")
                await db.rollback()


async def _refresh_loop() -> None:
    logger.info(
        "events_heatmap_daily refresher started (interval=%ds)",
        REFRESH_INTERVAL_SECONDS,
    )
    while True:
        try:
            await _refresh_once()
        except asyncio.CancelledError:
            logger.info("heatmap mv refresher cancelled")
            raise
        except Exception:
            logger.exception("heatmap mv refresh error")
        try:
            await asyncio.sleep(REFRESH_INTERVAL_SECONDS)
        except asyncio.CancelledError:
            logger.info("heatmap mv refresher cancelled (during sleep)")
            raise


async def start_heatmap_mv_refresh() -> asyncio.Task:
    if os.environ.get("ENABLE_HEATMAP_MV_REFRESH", "1") == "0":

        async def _noop() -> None:
            # Park forever (cancellable) so the supervisor's task set stays stable.
            await asyncio.Event().wait()

        return asyncio.create_task(_noop(), name="heatmap-mv-refresh-disabled")
    return asyncio.create_task(_refresh_loop(), name="heatmap-mv-refresh")
