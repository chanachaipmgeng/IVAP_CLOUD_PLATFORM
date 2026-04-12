"""Redis queue / worker heartbeat snapshot for superadmin dashboards."""

from __future__ import annotations

from typing import Any

from app.services.redis_service import TASK_QUEUE_KEY


async def get_redis_observability(redis_client: Any) -> dict[str, Any]:
    """Return task queue length and active worker heartbeat keys (values are JSON payloads)."""
    task_queue_length = 0
    try:
        task_queue_length = int(await redis_client.llen(TASK_QUEUE_KEY))
    except Exception:
        pass

    workers: list[dict[str, Any]] = []
    try:
        async for raw_key in redis_client.scan_iter("ai_vision:worker_heartbeat:*"):
            key = raw_key.decode() if isinstance(raw_key, bytes) else str(raw_key)
            val = await redis_client.get(key)
            if val is None:
                continue
            text = val.decode() if isinstance(val, bytes) else str(val)
            workers.append({"key": key, "payload_preview": text[:200]})
    except Exception:
        pass

    return {
        "task_queue_key": TASK_QUEUE_KEY,
        "task_queue_length": task_queue_length,
        "worker_heartbeats": workers,
        "worker_count": len(workers),
    }
