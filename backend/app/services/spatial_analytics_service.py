"""Spatial analytics — bounding-box heatmap + dwell-time estimation.

Workers are expected to include bounding box data in ``event.payload`` as::

    {
        "detections": [
            {"bbox": [x1, y1, x2, y2], "label": "person", "confidence": 0.92},
            ...
        ]
    }

These functions aggregate centroid positions into an NxN grid for a spatial
heatmap, and estimate dwell time from sequential detections of the same
object type within a camera.
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import redis.asyncio as aioredis
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.event import Event
from app.services.dashboard_service import apply_event_filters

logger = logging.getLogger(__name__)

# ── Grid size for spatial heatmap (NxN cells) ──
GRID_SIZE = 20  # 20×20 = 400 cells

# Redis key prefix สำหรับแคชผลลัพธ์ heatmap (รวม dwell-time)
SPATIAL_CACHE_PREFIX = "ai_vision:spatial_analytics:"


def _spatial_cache_key(kind: str, parts: dict[str, Any]) -> str:
    raw = json.dumps(parts, sort_keys=True, default=str, separators=(",", ":"))
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:40]
    return f"{SPATIAL_CACHE_PREFIX}{kind}:{digest}"


async def _cache_get_json(
    redis: aioredis.Redis | None, key: str
) -> dict[str, Any] | None:
    if redis is None:
        return None
    try:
        raw = await redis.get(key)
    except Exception:
        logger.exception("spatial cache get failed (key=%s)", key)
        return None
    if not raw:
        return None
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8")
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


async def _cache_set_json(
    redis: aioredis.Redis | None, key: str, value: dict[str, Any], ttl: int
) -> None:
    if redis is None or ttl <= 0:
        return
    try:
        await redis.set(key, json.dumps(value, separators=(",", ":")), ex=ttl)
    except Exception:
        logger.exception("spatial cache set failed (key=%s)", key)


def _range_exceeds_threshold(
    start_date: datetime | None,
    end_date: datetime | None,
    *,
    hours: int,
) -> bool:
    """ช่วงเวลา effective ของ query มากกว่า ``hours`` หรือไม่.

    Heuristic: ถ้า ``start_date`` ไม่ระบุ → ถือเป็น “ทุกอย่าง” (มากเกินเสมอ).
    """
    if start_date is None:
        return True
    end = end_date or datetime.now(UTC)
    return (end - start_date).total_seconds() > hours * 3600


async def _try_query_heatmap_mv(
    db: AsyncSession,
    cid: UUID | None,
    *,
    start_date: datetime | None,
    end_date: datetime | None,
    camera_id: UUID | None,
) -> dict[str, Any] | None:
    """อ่านจาก materialized view ``events_heatmap_daily`` ถ้ามี.

    คืน ``None`` เมื่อ MV ยังไม่อยู่ — ให้ caller fallback ไปยัง on-the-fly
    """
    # ตรวจการมีอยู่ของ MV เพียงครั้งเดียวต่อ session (cache ใน app-state ก็ได้ภายหลัง)
    exists = (
        await db.execute(
            text("SELECT 1 FROM pg_matviews WHERE matviewname = 'events_heatmap_daily'")
        )
    ).scalar()
    if exists is None:
        return None

    where_parts: list[str] = []
    params: dict[str, Any] = {}
    if cid is not None:
        where_parts.append("company_id = :cid")
        params["cid"] = str(cid)
    if camera_id is not None:
        where_parts.append("camera_id = :camid")
        params["camid"] = str(camera_id)
    if start_date is not None:
        where_parts.append("day >= :sd_day")
        params["sd_day"] = start_date.date()
    if end_date is not None:
        where_parts.append("day <= :ed_day")
        params["ed_day"] = end_date.date()

    where_clause = " AND ".join(where_parts) if where_parts else "TRUE"
    # S608: only static, code-owned predicates are interpolated; all values are
    # SQLAlchemy bound parameters (`:name`).
    sql = text(f"""
        SELECT col, row_idx, SUM(cnt)::bigint AS cnt
        FROM events_heatmap_daily
        WHERE {where_clause}
        GROUP BY col, row_idx
        ORDER BY cnt DESC
    """)  # noqa: S608
    try:
        result = await db.execute(sql, params)
        rows = result.all()
    except Exception:
        logger.exception("heatmap MV query failed — fallback to on-the-fly")
        return None

    cells = [
        {"col": int(r.col), "row": int(r.row_idx), "count": int(r.cnt)} for r in rows
    ]
    max_count = max((c["count"] for c in cells), default=0)
    return {
        "grid_size": 20,
        "cells": cells,
        "max_count": max_count,
        "source": "materialized_view",
    }


async def get_spatial_heatmap_payload(
    db: AsyncSession,
    cid: UUID | None,
    *,
    start_date: datetime | None,
    end_date: datetime | None,
    pipeline_id: UUID | None,
    camera_id: UUID | None,
    grid_size: int = GRID_SIZE,
    redis: aioredis.Redis | None = None,
) -> dict[str, Any]:
    """Aggregate detection centroids into a grid for spatial heatmap.

    Uses PostgreSQL JSONB array unpacking to extract bounding boxes from
    ``event.payload->'detections'``.  Each detection's centroid is mapped
    to a grid cell ``(col, row)`` and counted.

    Returns ``{"grid_size": N, "cells": [{"col": int, "row": int, "count": int}, ...], "max_count": int}``.

    Caching: ห่อด้วย Redis JSON cache (TTL = ``SPATIAL_HEATMAP_CACHE_TTL_SECONDS``);
    ใช้ key รวมตัวกรองทั้งหมด เพื่อให้ผู้เช่าหลายรายไม่ปะทะคีย์.
    """
    settings = get_settings()
    ttl = settings.SPATIAL_HEATMAP_CACHE_TTL_SECONDS
    cache_key = _spatial_cache_key(
        "heatmap",
        {
            "cid": str(cid) if cid else None,
            "sd": start_date.isoformat() if start_date else None,
            "ed": end_date.isoformat() if end_date else None,
            "pid": str(pipeline_id) if pipeline_id else None,
            "cam": str(camera_id) if camera_id else None,
            "grid": grid_size,
            "v": 2,
        },
    )
    cached = await _cache_get_json(redis, cache_key)
    if cached is not None:
        return cached

    conn = await db.connection()
    if conn.dialect.name != "postgresql":
        return {"grid_size": grid_size, "cells": [], "max_count": 0}

    # ── Route หนทาง (Phase 2 + 6 plan) ──
    # 1. ช่วง > 7 วัน → ClickHouse OLAP (เร็วที่สุด)
    # 2. ช่วง > 24 ชั่วโมง → PostgreSQL Materialized View (ปานกลาง)
    # 3. ช่วง ≤ 24 ชั่วโมง / grid พิเศษ / กรอง pipeline_id → on-the-fly SQL (เดิม)
    if grid_size == 20 and pipeline_id is None:
        if _range_exceeds_threshold(start_date, end_date, hours=24 * 7):
            from app.services import clickhouse_client

            ch_payload = clickhouse_client.query_heatmap_long_range(
                cid,
                start_date=start_date,
                end_date=end_date,
                camera_id=camera_id,
            )
            if ch_payload is not None:
                await _cache_set_json(redis, cache_key, ch_payload, ttl)
                return ch_payload
            # ตก fallback → ลอง PG MV

        if _range_exceeds_threshold(start_date, end_date, hours=24):
            mv_payload = await _try_query_heatmap_mv(
                db,
                cid,
                start_date=start_date,
                end_date=end_date,
                camera_id=camera_id,
            )
            if mv_payload is not None:
                await _cache_set_json(redis, cache_key, mv_payload, ttl)
                return mv_payload
            # ตก fallback → ใช้ on-the-fly ต่อด้านล่าง

    # Build base WHERE clause parts
    where_parts: list[str] = [
        "e.payload IS NOT NULL",
        "e.payload->'detections' IS NOT NULL",
    ]
    params: dict[str, Any] = {"grid": grid_size}
    if cid is not None:
        where_parts.append("e.company_id = :cid")
        params["cid"] = str(cid)
    if start_date is not None:
        where_parts.append("e.created_at >= :sd")
        params["sd"] = start_date
    if end_date is not None:
        where_parts.append("e.created_at <= :ed")
        params["ed"] = end_date
    if pipeline_id is not None:
        where_parts.append("e.pipeline_id = :pid")
        params["pid"] = str(pipeline_id)
    if camera_id is not None:
        where_parts.append("e.camera_id = :camid")
        params["camid"] = str(camera_id)

    where_clause = " AND ".join(where_parts)

    # S608: only static, code-owned predicates are interpolated; all values are
    # SQLAlchemy bound parameters (`:name`).
    sql = text(f"""
        WITH det AS (
            SELECT
                jsonb_array_elements(e.payload->'detections') AS d
            FROM events e
            WHERE {where_clause}
        ),
        centroids AS (
            SELECT
                (((d->>'bbox')::jsonb->>0)::float + ((d->>'bbox')::jsonb->>2)::float) / 2.0 AS cx,
                (((d->>'bbox')::jsonb->>1)::float + ((d->>'bbox')::jsonb->>3)::float) / 2.0 AS cy
            FROM det
            WHERE d->'bbox' IS NOT NULL
              AND jsonb_array_length(d->'bbox') >= 4
        ),
        grid_cells AS (
            SELECT
                LEAST(FLOOR(cx * :grid)::int, :grid - 1) AS col,
                LEAST(FLOOR(cy * :grid)::int, :grid - 1) AS row_idx,
                COUNT(*) AS cnt
            FROM centroids
            WHERE cx >= 0 AND cx <= 1 AND cy >= 0 AND cy <= 1
            GROUP BY col, row_idx
        )
        SELECT col, row_idx, cnt FROM grid_cells ORDER BY cnt DESC
    """)  # noqa: S608

    try:
        result = await db.execute(sql, params)
        rows = result.all()
    except Exception:
        logger.exception("Spatial heatmap query failed")
        return {"grid_size": grid_size, "cells": [], "max_count": 0}

    cells = [{"col": r.col, "row": r.row_idx, "count": r.cnt} for r in rows]
    max_count = max((c["count"] for c in cells), default=0)
    out = {"grid_size": grid_size, "cells": cells, "max_count": max_count}
    await _cache_set_json(redis, cache_key, out, ttl)
    return out


async def get_dwell_time_payload(
    db: AsyncSession,
    cid: UUID | None,
    *,
    start_date: datetime | None,
    end_date: datetime | None,
    pipeline_id: UUID | None,
    camera_id: UUID | None,
    redis: aioredis.Redis | None = None,
) -> dict[str, Any]:
    """Estimate dwell time per camera by analyzing time gaps between sequential events.

    Groups events by (camera_id, event_type) and calculates the average
    duration of "sessions" — defined as a cluster of events separated
    by no more than 5 minutes.

    Returns ``{"cameras": [{"camera_id": str, "camera_name": str, "avg_dwell_seconds": float, "sessions": int}, ...]}``.
    """
    from app.models.vision import Camera

    settings = get_settings()
    ttl = settings.SPATIAL_HEATMAP_CACHE_TTL_SECONDS
    cache_key = _spatial_cache_key(
        "dwell",
        {
            "cid": str(cid) if cid else None,
            "sd": start_date.isoformat() if start_date else None,
            "ed": end_date.isoformat() if end_date else None,
            "pid": str(pipeline_id) if pipeline_id else None,
            "cam": str(camera_id) if camera_id else None,
            "v": 1,
        },
    )
    cached = await _cache_get_json(redis, cache_key)
    if cached is not None:
        return cached

    # Build the query: events ordered by camera + type + time
    query = select(
        Event.camera_id,
        Camera.name.label("camera_name"),
        Event.event_type,
        Event.created_at,
    ).join(Camera, Camera.id == Event.camera_id, isouter=True)
    query = apply_event_filters(
        query, cid, start_date, end_date, pipeline_id, camera_id
    )
    query = query.where(Event.camera_id.isnot(None)).order_by(
        Event.camera_id,
        Event.event_type,
        Event.created_at,
    )
    rows = (await db.execute(query)).all()

    SESSION_GAP = timedelta(minutes=5)

    # Track per-camera dwell sessions
    camera_stats: dict[str, dict[str, Any]] = {}

    prev_key: tuple | None = None
    session_start: datetime | None = None
    prev_time: datetime | None = None

    def _flush_session(
        cam_id: str, cam_name: str, start: datetime, end: datetime
    ) -> None:
        dur = (end - start).total_seconds()
        if dur < 1:
            return
        key = cam_id
        if key not in camera_stats:
            camera_stats[key] = {
                "camera_id": cam_id,
                "camera_name": cam_name,
                "total_dwell": 0.0,
                "sessions": 0,
            }
        camera_stats[key]["total_dwell"] += dur
        camera_stats[key]["sessions"] += 1

    for row in rows:
        cur_key = (str(row.camera_id), row.event_type)
        cam_name_val = row.camera_name or "Unknown"

        if cur_key != prev_key:
            # Flush previous session
            if prev_key and session_start and prev_time:
                _flush_session(prev_key[0], cam_name_val, session_start, prev_time)
            session_start = row.created_at
            prev_time = row.created_at
            prev_key = cur_key
            continue

        gap = row.created_at - prev_time if prev_time else timedelta(0)
        if gap > SESSION_GAP:
            # End of previous session
            if session_start and prev_time:
                _flush_session(cur_key[0], cam_name_val, session_start, prev_time)
            session_start = row.created_at
        prev_time = row.created_at

    # Flush final session
    if prev_key and session_start and prev_time:
        _flush_session(prev_key[0], "", session_start, prev_time)

    cameras = []
    for stat in sorted(
        camera_stats.values(), key=lambda s: s["total_dwell"], reverse=True
    ):
        avg = stat["total_dwell"] / stat["sessions"] if stat["sessions"] else 0
        cameras.append(
            {
                "camera_id": stat["camera_id"],
                "camera_name": stat["camera_name"],
                "avg_dwell_seconds": round(avg, 1),
                "total_dwell_seconds": round(stat["total_dwell"], 1),
                "sessions": stat["sessions"],
            }
        )

    out = {"cameras": cameras}
    await _cache_set_json(redis, cache_key, out, ttl)
    return out
