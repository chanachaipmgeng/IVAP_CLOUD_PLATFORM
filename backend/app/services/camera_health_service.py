"""Phase 4.6 — camera health scoring + dashboard heatmap.

Worker writes one row per camera per hour bucket via
:func:`upsert_camera_health`. Frontend reads aggregates via
:func:`get_camera_health_heatmap` to draw the SOC dashboard heatmap.

Blur and brightness are computed with OpenCV when available; callers in
test harnesses may pass pre-computed scalars directly.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.camera_health import CameraHealthScore

logger = logging.getLogger(__name__)


def compute_blur_score(image_bgr: Any) -> float | None:
    """Laplacian variance — higher = sharper image. ``None`` when OpenCV missing."""
    try:
        import cv2  # type: ignore[import-not-found]
    except ModuleNotFoundError:
        return None
    if image_bgr is None:
        return None
    try:
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        return float(cv2.Laplacian(gray, cv2.CV_64F).var())
    except Exception:
        return None


def compute_brightness(image_bgr: Any) -> float | None:
    """Mean V channel (0–255) — proxy for scene brightness."""
    try:
        import cv2  # type: ignore[import-not-found]
    except ModuleNotFoundError:
        return None
    if image_bgr is None:
        return None
    try:
        hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
        return float(hsv[..., 2].mean())
    except Exception:
        return None


def _current_bucket() -> datetime:
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    return now


async def upsert_camera_health(
    db: AsyncSession,
    *,
    camera_id: UUID,
    company_id: UUID,
    avg_fps: float | None = None,
    avg_confidence: float | None = None,
    blur_score: float | None = None,
    brightness: float | None = None,
    last_event_ts: datetime | None = None,
    frames_observed: int = 0,
    events_observed: int = 0,
) -> None:
    """Insert or update the hourly bucket row for ``camera_id``.

    Uses Postgres ``INSERT … ON CONFLICT … DO UPDATE`` so the worker can call
    this once per frame batch without first reading the row.
    """
    bucket = _current_bucket()
    values: dict[str, Any] = {
        "camera_id": camera_id,
        "company_id": company_id,
        "bucket_ts": bucket,
        "avg_fps": avg_fps,
        "avg_confidence": avg_confidence,
        "blur_score": blur_score,
        "brightness": brightness,
        "last_event_ts": last_event_ts,
        "frame_count": int(frames_observed),
        "event_count": int(events_observed),
    }

    stmt = pg_insert(CameraHealthScore).values(**values)
    update_cols = {
        # Running EWMA-style update; for the MVP we just overwrite scalar
        # fields with the latest sample. A future revision can switch to a
        # proper time-weighted moving average.
        "avg_fps": stmt.excluded.avg_fps,
        "avg_confidence": stmt.excluded.avg_confidence,
        "blur_score": stmt.excluded.blur_score,
        "brightness": stmt.excluded.brightness,
        "last_event_ts": stmt.excluded.last_event_ts,
        "frame_count": CameraHealthScore.frame_count + stmt.excluded.frame_count,
        "event_count": CameraHealthScore.event_count + stmt.excluded.event_count,
    }
    stmt = stmt.on_conflict_do_update(
        index_elements=["camera_id", "bucket_ts"], set_=update_cols
    )
    try:
        await db.execute(stmt)
        await db.flush()
    except Exception:
        # SQLite test fixture doesn't speak ON CONFLICT — fall back to a plain
        # SELECT + INSERT/UPDATE so unit tests keep passing.
        logger.debug("ON CONFLICT path unavailable; falling back to SELECT/UPSERT")
        existing = await db.scalar(
            select(CameraHealthScore).where(
                CameraHealthScore.camera_id == camera_id,
                CameraHealthScore.bucket_ts == bucket,
            )
        )
        if existing is None:
            db.add(CameraHealthScore(**values))
        else:
            for k in (
                "avg_fps",
                "avg_confidence",
                "blur_score",
                "brightness",
                "last_event_ts",
            ):
                if values[k] is not None:
                    setattr(existing, k, values[k])
            existing.frame_count = (existing.frame_count or 0) + int(frames_observed)
            existing.event_count = (existing.event_count or 0) + int(events_observed)
        await db.flush()


async def get_camera_health_heatmap(
    db: AsyncSession,
    *,
    company_id: UUID | None,
    hours: int = 24,
) -> list[dict[str, Any]]:
    """Return latest health snapshot per camera for the heatmap dashboard."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=int(hours))
    stmt = select(CameraHealthScore).where(CameraHealthScore.bucket_ts >= cutoff)
    if company_id is not None:
        stmt = stmt.where(CameraHealthScore.company_id == company_id)
    rows = await db.execute(stmt)
    by_cam: dict[UUID, dict[str, Any]] = {}
    for row in rows.scalars().all():
        cur = by_cam.get(row.camera_id)
        if cur is None or row.bucket_ts > cur["bucket_ts"]:
            by_cam[row.camera_id] = {
                "camera_id": str(row.camera_id),
                "bucket_ts": row.bucket_ts,
                "avg_fps": row.avg_fps,
                "avg_confidence": row.avg_confidence,
                "blur_score": row.blur_score,
                "brightness": row.brightness,
                "last_event_ts": row.last_event_ts,
                "frame_count": row.frame_count,
                "event_count": row.event_count,
            }
    if by_cam:
        from app.models.vision import Camera

        cam_ids = list(by_cam.keys())
        name_rows = await db.execute(
            select(Camera.id, Camera.name).where(Camera.id.in_(cam_ids))  # noqa: company-id
        )
        names = {r[0]: r[1] for r in name_rows.all()}
        for cam_id, payload in by_cam.items():
            payload["name"] = names.get(cam_id)
    return sorted(by_cam.values(), key=lambda x: x["camera_id"])
