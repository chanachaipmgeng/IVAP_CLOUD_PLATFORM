"""Notification delivery audit rows."""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification_delivery import NotificationDelivery


async def record_delivery(
    db: AsyncSession,
    *,
    company_id: UUID,
    event_id: UUID | None,
    channel: str,
    status: str,
    latency_ms: float | None = None,
    error_detail: str | None = None,
    detail: dict[str, Any] | None = None,
) -> NotificationDelivery:
    row = NotificationDelivery(
        id=uuid4(),
        company_id=company_id,
        event_id=event_id,
        channel=channel,
        status=status,
        latency_ms=latency_ms,
        error_detail=error_detail,
        detail=detail,
    )
    db.add(row)
    await db.flush()
    return row


async def list_deliveries_for_event(
    db: AsyncSession,
    company_id: UUID,
    event_id: UUID,
    *,
    limit: int = 50,
) -> list[NotificationDelivery]:
    result = await db.execute(
        select(NotificationDelivery)
        .where(
            NotificationDelivery.company_id == company_id,
            NotificationDelivery.event_id == event_id,
        )
        .order_by(NotificationDelivery.created_at.desc())
        .limit(limit)
    )
    return list(result.scalars().all())


async def list_all_deliveries(
    db: AsyncSession,
    company_id: UUID,
    *,
    limit: int = 50,
) -> list[NotificationDelivery]:
    result = await db.execute(
        select(NotificationDelivery)
        .where(
            NotificationDelivery.company_id == company_id,
        )
        .order_by(NotificationDelivery.created_at.desc())
        .limit(limit)
    )
    return list(result.scalars().all())
