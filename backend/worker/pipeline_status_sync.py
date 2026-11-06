"""อัปเดตสถานะ pipeline ในฐานข้อมูลจาก inference worker (เช่น fatal error)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update

from app.db.session import AsyncSessionLocal
from app.models.pipeline_run_log import PipelineRunLog
from app.models.vision import Pipeline

logger = logging.getLogger(__name__)


async def persist_pipeline_row_status(
    pipeline_id: str,
    status: str,
    *,
    is_active: bool,
    error_message: str | None = None,
    worker_id: str | None = None,
) -> None:
    try:
        pid = UUID(str(pipeline_id))
    except ValueError:
        logger.warning(
            "persist_pipeline_row_status: invalid pipeline_id=%r", pipeline_id
        )
        return
    now = datetime.now(UTC)
    values: dict = {"status": status, "is_active": is_active}
    if status == "error":
        values["last_error_message"] = (error_message or "Pipeline error")[:4000]
        values["last_error_at"] = now
    elif status == "running":
        values["last_error_message"] = None
        values["last_error_at"] = None
        values["last_started_at"] = now
    elif status == "stopped":
        values["last_stopped_at"] = now
    async with AsyncSessionLocal() as db:
        row = await db.execute(
            select(
                Pipeline.id, Pipeline.company_id, Pipeline.active_ai_model_version_id
            ).where(Pipeline.id == pid)
        )
        found = row.one_or_none()
        if found is None:
            logger.warning(
                "persist_pipeline_row_status: pipeline not found %s", pipeline_id
            )
            return
        _, company_id, version_id = found
        await db.execute(
            update(Pipeline).where(Pipeline.id == pid).values(**values),
        )
        if status == "error":
            db.add(
                PipelineRunLog(
                    pipeline_id=pid,
                    company_id=company_id,
                    action="error",
                    status="error",
                    worker_id=worker_id,
                    ai_model_version_id=version_id,
                    error_message=values.get("last_error_message"),
                    created_at=now,
                )
            )
        await db.commit()
    logger.info(
        "Pipeline %s persisted status=%s is_active=%s",
        pipeline_id,
        status,
        is_active,
    )
