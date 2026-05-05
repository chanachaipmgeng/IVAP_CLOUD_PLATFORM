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

import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text, literal_column
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event
from app.services.dashboard_service import apply_event_filters, resolve_company_id

logger = logging.getLogger(__name__)

# ── Grid size for spatial heatmap (NxN cells) ──
GRID_SIZE = 20  # 20×20 = 400 cells


async def get_spatial_heatmap_payload(
    db: AsyncSession,
    cid: UUID | None,
    *,
    start_date: datetime | None,
    end_date: datetime | None,
    pipeline_id: UUID | None,
    camera_id: UUID | None,
    grid_size: int = GRID_SIZE,
) -> dict[str, Any]:
    """Aggregate detection centroids into a grid for spatial heatmap.

    Uses PostgreSQL JSONB array unpacking to extract bounding boxes from
    ``event.payload->'detections'``.  Each detection's centroid is mapped
    to a grid cell ``(col, row)`` and counted.

    Returns ``{"grid_size": N, "cells": [{"col": int, "row": int, "count": int}, ...], "max_count": int}``.
    """
    conn = await db.connection()
    if conn.dialect.name != "postgresql":
        return {"grid_size": grid_size, "cells": [], "max_count": 0}

    # Build base WHERE clause parts
    where_parts: list[str] = ["e.payload IS NOT NULL", "e.payload->'detections' IS NOT NULL"]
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
    """)

    try:
        result = await db.execute(sql, params)
        rows = result.all()
    except Exception:
        logger.exception("Spatial heatmap query failed")
        return {"grid_size": grid_size, "cells": [], "max_count": 0}

    cells = [{"col": r.col, "row": r.row_idx, "count": r.cnt} for r in rows]
    max_count = max((c["count"] for c in cells), default=0)
    return {"grid_size": grid_size, "cells": cells, "max_count": max_count}


async def get_dwell_time_payload(
    db: AsyncSession,
    cid: UUID | None,
    *,
    start_date: datetime | None,
    end_date: datetime | None,
    pipeline_id: UUID | None,
    camera_id: UUID | None,
) -> dict[str, Any]:
    """Estimate dwell time per camera by analyzing time gaps between sequential events.

    Groups events by (camera_id, event_type) and calculates the average
    duration of "sessions" — defined as a cluster of events separated
    by no more than 5 minutes.

    Returns ``{"cameras": [{"camera_id": str, "camera_name": str, "avg_dwell_seconds": float, "sessions": int}, ...]}``.
    """
    from app.models.vision import Camera

    # Build the query: events ordered by camera + type + time
    query = (
        select(
            Event.camera_id,
            Camera.name.label("camera_name"),
            Event.event_type,
            Event.created_at,
        )
        .join(Camera, Camera.id == Event.camera_id, isouter=True)
    )
    query = apply_event_filters(query, cid, start_date, end_date, pipeline_id, camera_id)
    query = query.where(Event.camera_id.isnot(None)).order_by(
        Event.camera_id, Event.event_type, Event.created_at,
    )
    rows = (await db.execute(query)).all()

    SESSION_GAP = timedelta(minutes=5)

    # Track per-camera dwell sessions
    camera_stats: dict[str, dict[str, Any]] = {}

    prev_key: tuple | None = None
    session_start: datetime | None = None
    prev_time: datetime | None = None

    def _flush_session(cam_id: str, cam_name: str, start: datetime, end: datetime) -> None:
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
    for stat in sorted(camera_stats.values(), key=lambda s: s["total_dwell"], reverse=True):
        avg = stat["total_dwell"] / stat["sessions"] if stat["sessions"] else 0
        cameras.append({
            "camera_id": stat["camera_id"],
            "camera_name": stat["camera_name"],
            "avg_dwell_seconds": round(avg, 1),
            "total_dwell_seconds": round(stat["total_dwell"], 1),
            "sessions": stat["sessions"],
        })

    return {"cameras": cameras}
