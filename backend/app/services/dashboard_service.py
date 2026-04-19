"""Dashboard aggregates — shared filters, optional Redis cache, รวมหลายชุดสถิติในคำขอเดียว."""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import redis.asyncio as aioredis
from sqlalchemy import cast, func, select, Date
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.event import Event
from app.models.user import User, UserRole
from app.models.vision import Camera, Pipeline

logger = logging.getLogger(__name__)

CACHE_PREFIX = "ai_vision:dashboard_agg:"


def resolve_company_id(user: User, company_id: UUID | None = None) -> UUID | None:
    if user.role == UserRole.SUPERADMIN:
        return company_id
    return user.company_id


def apply_event_filters(
    query,
    cid: UUID | None,
    start_date: datetime | None,
    end_date: datetime | None,
    pipeline_id: UUID | None,
    camera_id: UUID | None,
):
    if cid is not None:
        query = query.where(Event.company_id == cid)
    if start_date is not None:
        query = query.where(Event.created_at >= start_date)
    if end_date is not None:
        query = query.where(Event.created_at <= end_date)
    if pipeline_id is not None:
        query = query.where(Event.pipeline_id == pipeline_id)
    if camera_id is not None:
        query = query.where(Event.camera_id == camera_id)
    return query


async def get_summary_payload(
    db: AsyncSession,
    cid: UUID | None,
    start_date: datetime | None,
    end_date: datetime | None,
    pipeline_id: UUID | None,
    camera_id: UUID | None,
) -> dict[str, int]:
    event_q = select(func.count()).select_from(Event)
    event_q = apply_event_filters(event_q, cid, start_date, end_date, pipeline_id, camera_id)

    pending_q = select(func.count()).select_from(Event).where(Event.status == "pending")
    pending_q = apply_event_filters(pending_q, cid, start_date, end_date, pipeline_id, camera_id)

    camera_q = select(func.count()).select_from(Camera).where(Camera.is_active == True)  # noqa: E712
    pipeline_q = select(func.count()).select_from(Pipeline).where(Pipeline.status == "running")

    if cid is not None:
        camera_q = camera_q.where(Camera.company_id == cid)
        pipeline_q = pipeline_q.filter(Pipeline.camera.has(Camera.company_id == cid))

    total_events = (await db.execute(event_q)).scalar_one()
    pending_events = (await db.execute(pending_q)).scalar_one()
    active_cameras = (await db.execute(camera_q)).scalar_one()
    running_pipelines = (await db.execute(pipeline_q)).scalar_one()

    return {
        "total_events": total_events,
        "pending_events": pending_events,
        "active_cameras": active_cameras,
        "running_pipelines": running_pipelines,
    }


async def get_events_by_day_payload(
    db: AsyncSession,
    cid: UUID | None,
    *,
    days: int | None,
    start_date: datetime | None,
    end_date: datetime | None,
    pipeline_id: UUID | None,
    camera_id: UUID | None,
) -> list[dict[str, Any]]:
    if start_date is None and days is not None:
        start_day = datetime.now(timezone.utc) - timedelta(days=days)
    elif start_date is None and days is None:
        start_day = datetime.now(timezone.utc) - timedelta(days=7)
    else:
        start_day = start_date

    date_col = cast(Event.created_at, Date)
    query = select(date_col.label("date"), func.count().label("count"))
    query = apply_event_filters(query, cid, start_day, end_date, pipeline_id, camera_id)
    query = query.group_by(date_col).order_by(date_col)
    rows = (await db.execute(query)).all()
    return [{"date": str(r.date), "count": r.count} for r in rows]


async def get_events_by_type_payload(
    db: AsyncSession,
    cid: UUID | None,
    *,
    type_days: int | None,
    start_date: datetime | None,
    end_date: datetime | None,
    pipeline_id: UUID | None,
    camera_id: UUID | None,
) -> list[dict[str, Any]]:
    if start_date is None and type_days is not None:
        start_type = datetime.now(timezone.utc) - timedelta(days=type_days)
    elif start_date is None and type_days is None:
        start_type = datetime.now(timezone.utc) - timedelta(days=30)
    else:
        start_type = start_date

    query = select(Event.event_type, func.count().label("count"))
    query = apply_event_filters(query, cid, start_type, end_date, pipeline_id, camera_id)
    query = query.group_by(Event.event_type).order_by(func.count().desc())
    rows = (await db.execute(query)).all()
    return [{"event_type": r.event_type, "count": r.count} for r in rows]


async def get_events_by_status_payload(
    db: AsyncSession,
    cid: UUID | None,
    start_date: datetime | None,
    end_date: datetime | None,
    pipeline_id: UUID | None,
    camera_id: UUID | None,
) -> list[dict[str, Any]]:
    query = select(Event.status, func.count().label("count"))
    query = apply_event_filters(query, cid, start_date, end_date, pipeline_id, camera_id)
    query = query.group_by(Event.status)
    rows = (await db.execute(query)).all()
    return [{"status": r.status, "count": r.count} for r in rows]


def _aggregates_cache_key(parts: dict[str, Any]) -> str:
    raw = json.dumps(parts, sort_keys=True, default=str, separators=(",", ":"))
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:40]
    return f"{CACHE_PREFIX}{digest}"


async def get_dashboard_aggregates(
    db: AsyncSession,
    redis: aioredis.Redis | None,
    *,
    user: User,
    company_id: UUID | None,
    days: int = 7,
    type_days: int | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    pipeline_id: UUID | None = None,
    camera_id: UUID | None = None,
) -> dict[str, Any]:
    """summary + events_by_day + events_by_type + events_by_status ในครั้งเดียว (แคช Redis สั้น)."""
    cid = resolve_company_id(user, company_id)
    effective_type_days = type_days if type_days is not None else days

    cache_parts = {
        "cid": str(cid) if cid else None,
        "days": days,
        "type_days": effective_type_days,
        "sd": start_date.isoformat() if start_date else None,
        "ed": end_date.isoformat() if end_date else None,
        "pid": str(pipeline_id) if pipeline_id else None,
        "cam": str(camera_id) if camera_id else None,
        "role": user.role,
    }
    cache_key = _aggregates_cache_key(cache_parts)
    ttl = get_settings().DASHBOARD_AGGREGATES_CACHE_TTL_SECONDS
    if redis is not None and ttl > 0:
        try:
            cached = await redis.get(cache_key)
            if cached:
                if isinstance(cached, (bytes, bytearray)):
                    cached = cached.decode("utf-8")
                return json.loads(cached)
        except Exception:
            logger.exception("dashboard aggregates cache get failed")

    summary = await get_summary_payload(
        db, cid, start_date, end_date, pipeline_id, camera_id,
    )
    events_by_day = await get_events_by_day_payload(
        db,
        cid,
        days=days,
        start_date=start_date,
        end_date=end_date,
        pipeline_id=pipeline_id,
        camera_id=camera_id,
    )
    events_by_type = await get_events_by_type_payload(
        db,
        cid,
        type_days=effective_type_days,
        start_date=start_date,
        end_date=end_date,
        pipeline_id=pipeline_id,
        camera_id=camera_id,
    )
    events_by_status = await get_events_by_status_payload(
        db, cid, start_date, end_date, pipeline_id, camera_id,
    )

    out = {
        "summary": summary,
        "events_by_day": events_by_day,
        "events_by_type": events_by_type,
        "events_by_status": events_by_status,
    }

    if redis is not None and ttl > 0:
        try:
            await redis.set(cache_key, json.dumps(out, separators=(",", ":")), ex=ttl)
        except Exception:
            logger.exception("dashboard aggregates cache set failed")

    return out
