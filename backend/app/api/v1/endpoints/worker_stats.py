"""Worker resource snapshots จาก Redis (เขียนโดย inference worker heartbeat)."""

import json
from typing import Any

from fastapi import APIRouter, Depends

from app.core.dependencies import RedisClient, require_role
from app.core.worker_redis_keys import (
    WORKER_CONTROL_CHANNEL,
    WORKER_RELOAD_RESULT_KEY_PREFIX,
)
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


@router.get("/reload-results")
async def get_worker_reload_results(
    redis: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
) -> dict[str, list[dict[str, Any]]]:
    """คืนผลล่าสุดจาก worker หลังรับคำสั่ง reload โมเดล (คีย์ ``ai_vision:worker_reload_result:*`` TTL ~120s)."""
    _ = current_user
    results: list[dict[str, Any]] = []
    pat = f"{WORKER_RELOAD_RESULT_KEY_PREFIX}*"
    async for key in redis.scan_iter(match=pat):
        k = key.decode() if isinstance(key, bytes) else str(key)
        raw = await redis.get(k)
        if not raw:
            continue
        s = raw.decode() if isinstance(raw, bytes) else raw
        try:
            row = json.loads(s)
        except json.JSONDecodeError:
            continue
        row["_redis_key"] = k
        results.append(row)
    results.sort(key=lambda r: float(r.get("timestamp") or 0.0), reverse=True)
    return {"results": results}


@router.post("/reload-models")
async def post_reload_worker_models(
    redis: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
) -> dict[str, int | str]:
    """สั่ง inference worker(s) ให้ล้างแคชโมเดลแล้ว warm ใหม่ (ผ่าน Redis pub/sub) เมื่อไม่มี pipeline/preview/enroll/playground ที่ใช้โมเดลอยู่."""
    _ = current_user
    payload = json.dumps({"action": "reload_models"}, separators=(",", ":"))
    n = await redis.publish(WORKER_CONTROL_CHANNEL, payload)
    return {"published": int(n), "channel": WORKER_CONTROL_CHANNEL}
