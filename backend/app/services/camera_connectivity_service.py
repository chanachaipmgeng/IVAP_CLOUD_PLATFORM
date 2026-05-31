"""Persist camera connectivity from ping results."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.vision import Camera


def _connectivity_from_ping(result: dict[str, Any]) -> str:
    if result.get("online"):
        return "online"
    err = str(result.get("error") or "").lower()
    if err in {"not_pingable", "unsupported"}:
        return "unknown"
    return "offline"


async def persist_ping_result(
    db: AsyncSession,
    camera: Camera,
    ping_result: dict[str, Any],
) -> Camera:
    now = datetime.now(timezone.utc)
    camera.last_ping_at = now
    camera.connectivity_status = _connectivity_from_ping(ping_result)
    lat = ping_result.get("latency_ms")
    camera.last_ping_latency_ms = int(lat) if lat is not None else None
    await db.flush()
    return camera
