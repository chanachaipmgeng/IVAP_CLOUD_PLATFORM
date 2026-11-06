"""Playground status, history, and result enrichment (tenant-scoped)."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import redis.asyncio as aioredis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.playground_queue import (
    PLAYGROUND_HISTORY_MAX,
    PLAYGROUND_HISTORY_TTL_SEC,
    PLAYGROUND_QUEUE_KEY,
    playground_history_key,
)
from app.models.vision import AIModel
from app.schemas.ai_studio_schema import (
    PlaygroundHistoryItem,
    PlaygroundHistoryResponse,
    PlaygroundInputMeta,
    PlaygroundMetricsPreview,
    PlaygroundModelPreviewResponse,
    PlaygroundModelUsed,
    PlaygroundStatusResponse,
)
from app.services import model_evaluation_service
from app.services.redis_service import TASK_QUEUE_KEY

logger = logging.getLogger(__name__)

_WORKER_HEARTBEAT_PREFIX = "ai_vision:worker_heartbeat:"


def _default_model_name(algorithm_code: str) -> str:
    code = (algorithm_code or "yolov8").lower()
    if code in ("insightface", "face_recognition", "face"):
        return "buffalo_l (platform default)"
    return "YOLOv8n (platform default)"


def _metric_float(metrics: dict[str, Any] | None, *keys: str) -> float | None:
    if not metrics:
        return None
    for key in keys:
        val = metrics.get(key)
        if isinstance(val, (int, float)):
            return float(val)
    return None


async def _resolve_ai_model(
    db: AsyncSession,
    company_id: UUID,
    model_path: str | None,
    algorithm_code: str,
) -> PlaygroundModelUsed:
    if model_path:
        row = await db.scalar(
            select(AIModel).where(
                AIModel.company_id == company_id,
                AIModel.file_path == model_path,
                AIModel.is_active.is_(True),
            )
        )
        if row is not None:
            return PlaygroundModelUsed(
                ai_model_id=row.id,
                name=row.name,
                file_path=row.file_path,
                model_type=row.model_type,
                version=row.version,
                is_default=False,
            )
        leaf = model_path.rsplit("/", 1)[-1]
        return PlaygroundModelUsed(
            name=leaf or model_path,
            file_path=model_path,
            is_default=False,
        )
    return PlaygroundModelUsed(
        name=_default_model_name(algorithm_code),
        is_default=True,
    )


async def _metrics_preview_for_model(
    db: AsyncSession,
    company_id: UUID,
    model: PlaygroundModelUsed,
) -> PlaygroundMetricsPreview | None:
    if model.ai_model_id is None:
        return None
    ai_row = await db.scalar(
        select(AIModel).where(
            AIModel.id == model.ai_model_id,
            AIModel.company_id == company_id,
        )
    )
    if ai_row is None:
        return None

    eval_row = None
    promoted = (ai_row.config or {}).get("promoted_evaluation_id")
    if promoted:
        try:
            eval_row = await model_evaluation_service.get_evaluation(
                db,
                company_id=company_id,
                evaluation_id=UUID(str(promoted)),
            )
        except (ValueError, TypeError):
            eval_row = None

    if eval_row is None:
        items, _ = await model_evaluation_service.list_evaluations(
            db,
            company_id=company_id,
            ai_model_id=model.ai_model_id,
            status="completed",
            skip=0,
            limit=1,
        )
        eval_row = items[0] if items else None

    if eval_row is None or eval_row.metrics is None:
        cfg_metrics = (ai_row.config or {}).get("metrics")
        if isinstance(cfg_metrics, dict) and cfg_metrics:
            return PlaygroundMetricsPreview(
                mAP50=_metric_float(cfg_metrics, "mAP50", "metrics/mAP50(B)"),
                mAP50_95=_metric_float(cfg_metrics, "mAP50-95", "metrics/mAP50-95(B)"),
                precision=_metric_float(
                    cfg_metrics, "precision", "metrics/precision(B)"
                ),
                recall=_metric_float(cfg_metrics, "recall", "metrics/recall(B)"),
            )
        return None

    metrics = eval_row.metrics or {}
    return PlaygroundMetricsPreview(
        evaluation_id=eval_row.id,
        mAP50=_metric_float(metrics, "mAP50", "metrics/mAP50(B)"),
        mAP50_95=_metric_float(metrics, "mAP50-95", "metrics/mAP50-95(B)"),
        precision=_metric_float(metrics, "precision", "metrics/precision(B)"),
        recall=_metric_float(metrics, "recall", "metrics/recall(B)"),
        completed_at=eval_row.completed_at,
    )


async def get_playground_status(redis: aioredis.Redis) -> PlaygroundStatusResponse:
    playground_queue_length = 0
    task_queue_length = 0
    workers_online = 0
    active_playground_jobs = 0
    try:
        playground_queue_length = int(await redis.llen(PLAYGROUND_QUEUE_KEY))
    except Exception:
        pass
    try:
        task_queue_length = int(await redis.llen(TASK_QUEUE_KEY))
    except Exception:
        pass
    try:
        async for raw_key in redis.scan_iter(match=f"{_WORKER_HEARTBEAT_PREFIX}*"):
            workers_online += 1
            if active_playground_jobs > 0:
                continue
            key = raw_key.decode() if isinstance(raw_key, bytes) else str(raw_key)
            val = await redis.get(key)
            if not val:
                continue
            text = val.decode() if isinstance(val, bytes) else val
            try:
                payload = json.loads(text)
                active_playground_jobs += int(
                    payload.get("active_playground_jobs") or 0
                )
            except json.JSONDecodeError:
                continue
    except Exception:
        logger.debug("playground status worker scan failed", exc_info=True)

    return PlaygroundStatusResponse(
        playground_queue_length=playground_queue_length,
        inference_workers_online=workers_online,
        active_playground_jobs=active_playground_jobs,
        task_queue_length=task_queue_length,
    )


async def list_playground_history(
    redis: aioredis.Redis,
    company_id: UUID,
    *,
    limit: int = 15,
) -> PlaygroundHistoryResponse:
    key = playground_history_key(str(company_id))
    cap = max(1, min(limit, PLAYGROUND_HISTORY_MAX))
    try:
        raw_items = await redis.lrange(key, 0, cap - 1)
    except Exception:
        return PlaygroundHistoryResponse(items=[])

    items: list[PlaygroundHistoryItem] = []
    for raw in raw_items:
        text = raw.decode() if isinstance(raw, bytes) else raw
        try:
            row = json.loads(text)
            items.append(PlaygroundHistoryItem.model_validate(row))
        except Exception:
            continue
    return PlaygroundHistoryResponse(items=items)


async def record_playground_history(
    redis: aioredis.Redis,
    company_id: UUID,
    item: PlaygroundHistoryItem,
) -> None:
    key = playground_history_key(str(company_id))
    payload = item.model_dump(mode="json")
    try:
        await redis.lpush(key, json.dumps(payload, separators=(",", ":")))
        if hasattr(redis, "ltrim"):
            await redis.ltrim(key, 0, PLAYGROUND_HISTORY_MAX - 1)
        if hasattr(redis, "expire"):
            await redis.expire(key, PLAYGROUND_HISTORY_TTL_SEC)
    except Exception:
        logger.debug("playground history write failed", exc_info=True)


async def get_model_preview(
    db: AsyncSession,
    company_id: UUID,
    *,
    model_path: str | None,
    algorithm_code: str,
) -> PlaygroundModelPreviewResponse:
    model_used = await _resolve_ai_model(db, company_id, model_path, algorithm_code)
    metrics_preview = await _metrics_preview_for_model(db, company_id, model_used)
    return PlaygroundModelPreviewResponse(
        model_used=model_used,
        metrics_preview=metrics_preview,
    )


async def finalize_playground_result(
    db: AsyncSession,
    redis: aioredis.Redis,
    company_id: UUID,
    raw: dict[str, Any],
    *,
    job_id: str,
    algorithm_code: str,
    model_path: str | None,
    source_kind: str,
    queue_wait_ms: float | None,
    file_size_bytes: int | None = None,
    original_filename: str | None = None,
    video_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Merge worker output with DB/Redis context for API response + history."""
    out = dict(raw)
    out["job_id"] = job_id
    if queue_wait_ms is not None:
        out["queue_wait_ms"] = round(queue_wait_ms, 1)

    worker_model = out.pop("model_used", None) or {}
    model_used = await _resolve_ai_model(db, company_id, model_path, algorithm_code)
    if isinstance(worker_model, dict):
        if worker_model.get("resolved_path") and not model_path:
            model_used.file_path = worker_model.get("resolved_path")
        if worker_model.get("is_default"):
            model_used.is_default = True
    out["model_used"] = model_used.model_dump(mode="json")

    metrics = await _metrics_preview_for_model(db, company_id, model_used)
    if metrics is not None:
        out["metrics_preview"] = metrics.model_dump(mode="json")

    worker_input = out.pop("input_meta", None) or {}
    input_meta = PlaygroundInputMeta(
        width=worker_input.get("width"),
        height=worker_input.get("height"),
        source_kind=source_kind,
        file_size_bytes=file_size_bytes,
        original_filename=original_filename,
        video_frame_count=(video_meta or {}).get("frame_count"),
        video_duration_sec=(video_meta or {}).get("duration_sec"),
        video_frames_used=(video_meta or {}).get("frames_used"),
    )
    out["input_meta"] = input_meta.model_dump(mode="json")

    detections = out.get("detections") or []
    history_item = PlaygroundHistoryItem(
        job_id=job_id,
        created_at=datetime.now(UTC),
        algorithm_code=algorithm_code,
        source_kind=source_kind,
        detection_count=len(detections),
        processing_time_ms=float(out.get("processing_time_ms") or 0),
        queue_wait_ms=queue_wait_ms,
        model_name=model_used.name,
        demo_mode=bool(out.get("demo_mode")),
    )
    await record_playground_history(redis, company_id, history_item)
    return out


def probe_video_metadata(
    video_bytes: bytes,
    *,
    filename: str | None = None,
    content_type: str | None = None,
) -> dict[str, Any]:
    """Best-effort container metadata (API-side, before first-frame extract)."""
    import os
    import tempfile

    import cv2

    from app.services.ai_studio_service import _video_temp_suffix

    suffix = _video_temp_suffix(filename, content_type)
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(video_bytes)
        path = tmp.name
    try:
        cap = cv2.VideoCapture(path)
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0)
        cap.release()
        duration_sec = None
        if fps > 0 and frame_count > 0:
            duration_sec = round(frame_count / fps, 2)
        return {
            "frame_count": frame_count if frame_count > 0 else None,
            "duration_sec": duration_sec,
            "frames_used": 1,
        }
    except Exception:
        return {"frames_used": 1}
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
