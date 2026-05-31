"""Worker fleet registry — sync from Redis heartbeats."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.governance import WorkerNode


async def upsert_worker_node(
    db: AsyncSession,
    *,
    worker_id: str,
    hostname: str | None = None,
    worker_type: str = "inference",
    metadata: dict[str, Any] | None = None,
) -> WorkerNode:
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(WorkerNode).where(WorkerNode.worker_id == worker_id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        row = WorkerNode(
            id=uuid4(),
            worker_id=worker_id,
            hostname=hostname,
            worker_type=worker_type,
            last_seen_at=now,
            metadata_=metadata,
        )
        db.add(row)
    else:
        row.last_seen_at = now
        if hostname:
            row.hostname = hostname
        if worker_type:
            row.worker_type = worker_type
        if metadata is not None:
            row.metadata_ = metadata
    await db.flush()
    return row


async def sync_worker_nodes_from_redis(
    db: AsyncSession,
    redis: Any,
) -> list[WorkerNode]:
    synced: list[WorkerNode] = []
    async for key in redis.scan_iter(match="ai_vision:worker_heartbeat:*"):
        k = key.decode() if isinstance(key, bytes) else str(key)
        raw = await redis.get(k)
        if not raw:
            continue
        s = raw.decode() if isinstance(raw, bytes) else raw
        try:
            payload = json.loads(s)
        except json.JSONDecodeError:
            continue
        worker_id = str(payload.get("worker_id") or k.rsplit(":", 1)[-1])
        hostname = payload.get("hostname")
        meta = {k: v for k, v in payload.items() if k not in {"worker_id", "hostname"}}
        row = await upsert_worker_node(
            db,
            worker_id=worker_id,
            hostname=str(hostname) if hostname else None,
            worker_type=str(payload.get("worker_type") or "inference"),
            metadata=meta or None,
        )
        synced.append(row)
    return synced


async def list_worker_nodes(db: AsyncSession) -> list[WorkerNode]:
    result = await db.execute(
        select(WorkerNode).order_by(WorkerNode.last_seen_at.desc().nullslast())
    )
    return list(result.scalars().all())
