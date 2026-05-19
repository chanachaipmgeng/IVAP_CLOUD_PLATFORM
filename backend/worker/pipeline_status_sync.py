"""อัปเดตสถานะ pipeline ในฐานข้อมูลจาก inference worker (เช่น fatal error)."""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy import update

from app.db.session import AsyncSessionLocal
from app.models.vision import Pipeline

logger = logging.getLogger(__name__)


async def persist_pipeline_row_status(
    pipeline_id: str,
    status: str,
    *,
    is_active: bool,
) -> None:
    try:
        pid = UUID(str(pipeline_id))
    except ValueError:
        logger.warning("persist_pipeline_row_status: invalid pipeline_id=%r", pipeline_id)
        return
    async with AsyncSessionLocal() as db:
        await db.execute(
            update(Pipeline)
            .where(Pipeline.id == pid)
            .values(status=status, is_active=is_active),
        )
        await db.commit()
    logger.info(
        "Pipeline %s persisted status=%s is_active=%s",
        pipeline_id,
        status,
        is_active,
    )
