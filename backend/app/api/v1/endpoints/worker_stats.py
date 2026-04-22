"""Worker resource snapshots จาก Redis (เขียนโดย inference worker heartbeat)."""

import json
from typing import Any

from fastapi import APIRouter, Depends

from app.core.dependencies import RedisClient, require_role
from app.models.user import User

router = APIRouter(prefix="/worker", tags=["Worker"])


@router.get("/stats")
async def get_worker_stats(
    redis: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
) -> dict[str, list[dict[str, Any]]]:
    """คืนรายการ heartbeat ล่าสุดต่อ worker_id (สแกนคีย์ ``ai_vision:worker_heartbeat:*``)."""
    _ = current_user
    workers: list[dict[str, Any]] = []
    async for key in redis.scan_iter(match="ai_vision:worker_heartbeat:*"):
        k = key.decode() if isinstance(key, bytes) else str(key)
        raw = await redis.get(k)
        if not raw:
            continue
        s = raw.decode() if isinstance(raw, bytes) else raw
        try:
            workers.append(json.loads(s))
        except json.JSONDecodeError:
            continue
    workers.sort(key=lambda w: str(w.get("worker_id", "")))
    return {"workers": workers}
