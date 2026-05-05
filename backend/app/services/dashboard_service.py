"""Dashboard aggregates — shared filters, optional Redis cache, รวมหลายชุดสถิติในคำขอเดียว."""

from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import redis.asyncio as aioredis
from sqlalchemy import Integer, cast, func, literal, select, Date
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.event import Event
from app.models.user import User, UserRole
from app.models.vision import Camera, Pipeline

logger = logging.getLogger(__name__)

CACHE_PREFIX = "ai_vision:dashboard_agg:"

_TZ_NAME_SAFE = re.compile(r"^[A-Za-z0-9_/\-\+]+$")


def normalize_heatmap_timezone(tz_name: str | None) -> str:
    """จำกัดรูปแบบชื่อ IANA ก่อนส่งเข้า ``timezone()`` ของ PostgreSQL."""
    if not tz_name or not isinstance(tz_name, str):
        return "UTC"
    s = tz_name.strip()
    if len(s) > 80 or not _TZ_NAME_SAFE.match(s):
        return "UTC"
    try:
        ZoneInfo(s)
    except ZoneInfoNotFoundError:
        return "UTC"
    return s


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


async def get_events_by_dow_hour_payload(
    db: AsyncSession,
    cid: UUID | None,
    *,
    type_days: int | None,
    start_date: datetime | None,
    end_date: datetime | None,
    pipeline_id: UUID | None,
    camera_id: UUID | None,
    heatmap_timezone: str | None = None,
) -> list[dict[str, Any]]:
    """PostgreSQL DOW 0=อาทิตย์ … 6=เสาร์; HOUR 0–23 ตาม ``heatmap_timezone`` (ค่าเริ่ม UTC)."""
    if start_date is None and type_days is not None:
        start_t = datetime.now(timezone.utc) - timedelta(days=type_days)
    elif start_date is None and type_days is None:
        start_t = datetime.now(timezone.utc) - timedelta(days=30)
    else:
        start_t = start_date

    tz = normalize_heatmap_timezone(heatmap_timezone)
    conn = await db.connection()
    if conn.dialect.name == "postgresql":
        local_ts = func.timezone(literal(tz), Event.created_at)
    else:
        # SQLite (เทส) ไม่มี ``timezone()`` — ใช้เวลาเก็บในฐานข้อมูลโดยตรง
        local_ts = Event.created_at
    dow_col = cast(func.extract("dow", local_ts), Integer)
    hour_col = cast(func.extract("hour", local_ts), Integer)
    query = select(dow_col.label("dow"), hour_col.label("hour"), func.count().label("count"))
    query = apply_event_filters(query, cid, start_t, end_date, pipeline_id, camera_id)
    query = query.group_by(dow_col, hour_col).order_by(dow_col, hour_col)
    rows = (await db.execute(query)).all()
    return [{"dow": int(r.dow), "hour": int(r.hour), "count": r.count} for r in rows]


async def get_events_by_day_and_type_payload(
    db: AsyncSession,
    cid: UUID | None,
    *,
    type_days: int | None,
    start_date: datetime | None,
    end_date: datetime | None,
    pipeline_id: UUID | None,
    camera_id: UUID | None,
) -> list[dict[str, Any]]:
    """GROUP BY (date, event_type) — ใช้สำหรับ stacked area chart ที่ต้องการข้อมูลจริงต่อวันต่อประเภท."""
    if start_date is None and type_days is not None:
        start_t = datetime.now(timezone.utc) - timedelta(days=type_days)
    elif start_date is None and type_days is None:
        start_t = datetime.now(timezone.utc) - timedelta(days=30)
    else:
        start_t = start_date

    date_col = cast(Event.created_at, Date)
    query = select(
        date_col.label("date"),
        Event.event_type,
        func.count().label("count"),
    )
    query = apply_event_filters(query, cid, start_t, end_date, pipeline_id, camera_id)
    query = query.group_by(date_col, Event.event_type).order_by(date_col, Event.event_type)
    rows = (await db.execute(query)).all()
    return [{"date": str(r.date), "event_type": r.event_type, "count": r.count} for r in rows]


async def get_top_cameras_payload(
    db: AsyncSession,
    cid: UUID | None,
    *,
    start_date: datetime | None,
    end_date: datetime | None,
    pipeline_id: UUID | None,
    camera_id: UUID | None,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Top-N cameras ranked by event count — for bar/table widget."""
    query = (
        select(
            Event.camera_id,
            Camera.name.label("camera_name"),
            func.count().label("count"),
        )
        .join(Camera, Camera.id == Event.camera_id, isouter=True)
    )
    query = apply_event_filters(query, cid, start_date, end_date, pipeline_id, camera_id)
    query = (
        query.where(Event.camera_id.isnot(None))
        .group_by(Event.camera_id, Camera.name)
        .order_by(func.count().desc())
        .limit(limit)
    )
    rows = (await db.execute(query)).all()
    return [
        {"camera_id": str(r.camera_id), "camera_name": r.camera_name or "Unknown", "count": r.count}
        for r in rows
    ]


async def get_top_pipelines_payload(
    db: AsyncSession,
    cid: UUID | None,
    *,
    start_date: datetime | None,
    end_date: datetime | None,
    pipeline_id: UUID | None,
    camera_id: UUID | None,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Top-N pipelines ranked by event count — for ranking table."""
    query = (
        select(
            Event.pipeline_id,
            Camera.name.label("camera_name"),
            func.count().label("count"),
        )
        .join(Pipeline, Pipeline.id == Event.pipeline_id, isouter=True)
        .join(Camera, Camera.id == Pipeline.camera_id, isouter=True)
    )
    query = apply_event_filters(query, cid, start_date, end_date, pipeline_id, camera_id)
    query = (
        query.group_by(Event.pipeline_id, Camera.name)
        .order_by(func.count().desc())
        .limit(limit)
    )
    rows = (await db.execute(query)).all()
    return [
        {
            "pipeline_id": str(r.pipeline_id),
            "camera_name": r.camera_name or "Unknown",
            "count": r.count,
        }
        for r in rows
    ]


async def get_hourly_distribution_payload(
    db: AsyncSession,
    cid: UUID | None,
    *,
    start_date: datetime | None,
    end_date: datetime | None,
    pipeline_id: UUID | None,
    camera_id: UUID | None,
    heatmap_timezone: str | None = None,
) -> list[dict[str, Any]]:
    """24-hour event distribution (aggregate all days) — for peak-hour bar chart."""
    tz = normalize_heatmap_timezone(heatmap_timezone)
    conn = await db.connection()
    if conn.dialect.name == "postgresql":
        local_ts = func.timezone(literal(tz), Event.created_at)
    else:
        local_ts = Event.created_at
    hour_col = cast(func.extract("hour", local_ts), Integer)
    query = select(hour_col.label("hour"), func.count().label("count"))
    query = apply_event_filters(query, cid, start_date, end_date, pipeline_id, camera_id)
    query = query.group_by(hour_col).order_by(hour_col)
    rows = (await db.execute(query)).all()
    return [{"hour": int(r.hour), "count": r.count} for r in rows]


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
    heatmap_timezone: str | None = None,
) -> dict[str, Any]:
    """summary + events_by_day + events_by_type + events_by_status ในครั้งเดียว (แคช Redis สั้น)."""
    cid = resolve_company_id(user, company_id)
    effective_type_days = type_days if type_days is not None else days
    tz_eff = normalize_heatmap_timezone(heatmap_timezone)

    cache_parts = {
        "cid": str(cid) if cid else None,
        "days": days,
        "type_days": effective_type_days,
        "sd": start_date.isoformat() if start_date else None,
        "ed": end_date.isoformat() if end_date else None,
        "pid": str(pipeline_id) if pipeline_id else None,
        "cam": str(camera_id) if camera_id else None,
        "role": user.role,
        "htz": tz_eff,
        "topn": True,
        "agg_v": 5,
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

    import asyncio

    (
        summary,
        events_by_day,
        events_by_type,
        events_by_status,
        events_by_dow_hour,
        events_by_day_and_type,
        top_cameras,
        top_pipelines,
        hourly_distribution,
    ) = await asyncio.gather(
        get_summary_payload(
            db, cid, start_date, end_date, pipeline_id, camera_id,
        ),
        get_events_by_day_payload(
            db, cid,
            days=days,
            start_date=start_date,
            end_date=end_date,
            pipeline_id=pipeline_id,
            camera_id=camera_id,
        ),
        get_events_by_type_payload(
            db, cid,
            type_days=effective_type_days,
            start_date=start_date,
            end_date=end_date,
            pipeline_id=pipeline_id,
            camera_id=camera_id,
        ),
        get_events_by_status_payload(
            db, cid, start_date, end_date, pipeline_id, camera_id,
        ),
        get_events_by_dow_hour_payload(
            db, cid,
            type_days=effective_type_days,
            start_date=start_date,
            end_date=end_date,
            pipeline_id=pipeline_id,
            camera_id=camera_id,
            heatmap_timezone=tz_eff,
        ),
        get_events_by_day_and_type_payload(
            db, cid,
            type_days=effective_type_days,
            start_date=start_date,
            end_date=end_date,
            pipeline_id=pipeline_id,
            camera_id=camera_id,
        ),
        get_top_cameras_payload(
            db, cid,
            start_date=start_date,
            end_date=end_date,
            pipeline_id=pipeline_id,
            camera_id=camera_id,
        ),
        get_top_pipelines_payload(
            db, cid,
            start_date=start_date,
            end_date=end_date,
            pipeline_id=pipeline_id,
            camera_id=camera_id,
        ),
        get_hourly_distribution_payload(
            db, cid,
            start_date=start_date,
            end_date=end_date,
            pipeline_id=pipeline_id,
            camera_id=camera_id,
            heatmap_timezone=tz_eff,
        ),
    )

    out = {
        "summary": summary,
        "events_by_day": events_by_day,
        "events_by_type": events_by_type,
        "events_by_status": events_by_status,
        "events_by_dow_hour": events_by_dow_hour,
        "events_by_day_and_type": events_by_day_and_type,
        "top_cameras": top_cameras,
        "top_pipelines": top_pipelines,
        "hourly_distribution": hourly_distribution,
        "events_heatmap_timezone": tz_eff,
    }

    if redis is not None and ttl > 0:
        try:
            await redis.set(cache_key, json.dumps(out, separators=(",", ":")), ex=ttl)
        except Exception:
            logger.exception("dashboard aggregates cache set failed")

    return out
