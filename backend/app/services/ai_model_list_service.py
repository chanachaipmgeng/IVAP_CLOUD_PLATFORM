"""Enriched AI model rows for tenant list UI."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.vision import Camera, Pipeline
from app.schemas.vision_schema import AIModelListItemResponse
from app.services import camera_service


def _metric_float(metrics: dict[str, Any] | None, *keys: str) -> float | None:
    if not metrics:
        return None
    for key in keys:
        val = metrics.get(key)
        if isinstance(val, (int, float)):
            return float(val)
    return None


async def list_ai_models_for_api(
    db: AsyncSession,
    company_id: UUID,
) -> list[AIModelListItemResponse]:
    models = await camera_service.list_ai_models(db, company_id)
    if not models:
        return []

    model_ids = [m.id for m in models]
    pipe_stmt = (
        select(Pipeline.model_id, func.count())
        .join(Camera, Pipeline.camera_id == Camera.id)
        .where(
            Camera.company_id == company_id,
            Pipeline.model_id.in_(model_ids),
        )
        .group_by(Pipeline.model_id)
    )
    pipe_rows = (await db.execute(pipe_stmt)).all()
    pipe_counts = {row[0]: int(row[1]) for row in pipe_rows}

    items: list[AIModelListItemResponse] = []
    for m in models:
        cfg = m.config if isinstance(m.config, dict) else {}
        metrics = cfg.get("metrics") if isinstance(cfg.get("metrics"), dict) else {}
        items.append(
            AIModelListItemResponse(
                id=m.id,
                company_id=m.company_id,
                name=m.name,
                model_type=m.model_type,
                file_path=m.file_path,
                version=m.version,
                config=m.config,
                is_active=m.is_active,
                created_at=m.created_at,
                updated_at=m.updated_at,
                pipelines_count=pipe_counts.get(m.id, 0),
                map50=_metric_float(metrics, "mAP50", "metrics/mAP50(B)"),
                map50_95=_metric_float(metrics, "mAP50-95", "metrics/mAP50-95(B)"),
                has_promoted_evaluation=bool(cfg.get("promoted_evaluation_id")),
            )
        )
    return items
