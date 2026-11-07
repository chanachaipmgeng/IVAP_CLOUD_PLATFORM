"""Notification + outbound delivery scheduling for persisted events."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event
from app.services.integration_service import (
    enqueue_scheduled_deliveries,
    schedule_deliveries_for_event,
)
from app.services.notification_service import notify_event

logger = logging.getLogger(__name__)


async def notify_persisted_event(
    db: AsyncSession,
    *,
    company_id: UUID,
    event_type: str,
    event_data: dict[str, Any],
    pipeline_notify: dict[str, Any] | None,
    saved_event: Event,
    redis_client: aioredis.Redis | None,
) -> None:
    """Notify channels + enqueue integration deliveries for one saved event."""
    await notify_event(
        db,
        company_id,
        event_type,
        event_data,
        pipeline_notify=pipeline_notify,
        event_id=saved_event.id,
    )
    scheduled = await schedule_deliveries_for_event(db, event=saved_event)
    await enqueue_scheduled_deliveries(db, redis_client, scheduled)


def pipeline_notify_from_ai_config(ai_config: Any) -> dict[str, Any] | None:
    if ai_config and isinstance(ai_config, dict):
        n = ai_config.get("notify")
        if isinstance(n, dict):
            return n
    return None
