"""Helpers for pipeline run log rows (Enterprise P2)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.pipeline_run_log import PipelineRunLog
from app.models.vision import AIModelVersion


def hash_ai_config(ai_config: dict[str, Any] | None) -> str | None:
    if not ai_config:
        return None
    payload = json.dumps(ai_config, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


async def resolve_current_ai_model_version_id(
    db: AsyncSession,
    ai_model_id: UUID,
) -> UUID | None:
    row = await db.execute(
        select(AIModelVersion.id)
        .where(
            AIModelVersion.ai_model_id == ai_model_id,
            AIModelVersion.is_current.is_(True),
        )
        .limit(1)
    )
    return row.scalar_one_or_none()


async def append_pipeline_run_log(
    db: AsyncSession,
    *,
    pipeline_id: UUID,
    company_id: UUID,
    action: str,
    status: str,
    user_id: UUID | None = None,
    worker_id: str | None = None,
    ai_model_version_id: UUID | None = None,
    error_message: str | None = None,
    detail: dict | None = None,
) -> PipelineRunLog:
    entry = PipelineRunLog(
        pipeline_id=pipeline_id,
        company_id=company_id,
        action=action,
        status=status,
        user_id=user_id,
        worker_id=worker_id,
        ai_model_version_id=ai_model_version_id,
        error_message=error_message,
        detail=detail,
        created_at=datetime.now(timezone.utc),
    )
    db.add(entry)
    await db.flush()
    return entry
