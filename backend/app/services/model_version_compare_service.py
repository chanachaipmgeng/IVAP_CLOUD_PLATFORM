"""Compare a candidate model version with the active version on ai-core."""

from __future__ import annotations

import asyncio
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_studio import DatasetVersion
from app.models.vision import AIModelVersion
from app.schemas.vision_schema import AIModelVersionCompareResponse
from app.services import ai_core_registry, camera_service


def _label(row: AIModelVersion) -> str:
    return (row.version_label or "").strip()


async def compare_candidate_with_active(
    db: AsyncSession,
    model_id: UUID,
    company_id: UUID,
) -> AIModelVersionCompareResponse:
    model = await camera_service.get_ai_model(db, model_id, company_id)
    model_key = ai_core_registry.ai_core_model_key(company_id, model.name)
    if not ai_core_registry.ai_core_registry_enabled():
        return AIModelVersionCompareResponse(
            available=False,
            reason="registry_disabled",
            model_key=model_key,
        )

    stmt = (
        select(AIModelVersion)
        .where(AIModelVersion.ai_model_id == model.id)
        .order_by(AIModelVersion.created_at.desc())
    )
    rows = list((await db.execute(stmt)).scalars().all())
    labeled = [row for row in rows if _label(row)]
    current = next((row for row in labeled if row.is_current), None)
    if current is None and (model.version or "").strip():
        current = next(
            (row for row in labeled if _label(row) == (model.version or "").strip()),
            None,
        )
    candidate = next(
        (row for row in labeled if current is None or row.id != current.id),
        None,
    )
    if current is None or candidate is None or _label(candidate) == _label(current):
        return AIModelVersionCompareResponse(
            available=False,
            reason="need_two_versions",
            model_key=model_key,
        )

    dataset_uri = await _stage_version_dataset(db, candidate, current)
    result = await ai_core_registry.compare_model_versions(
        model_key,
        _label(candidate),
        baseline=_label(current),
        dataset_uri=dataset_uri,
    )
    if result is None:
        return AIModelVersionCompareResponse(
            available=False,
            reason="compare_failed",
            model_key=model_key,
            candidate_version=_label(candidate),
            baseline_version=_label(current),
        )
    return AIModelVersionCompareResponse(
        available=True,
        model_key=model_key,
        candidate_version=str(result.get("candidateVersion") or _label(candidate)),
        baseline_version=str(result.get("baselineVersion") or _label(current)),
        candidate_score=_as_float(result.get("candidateScore")),
        baseline_score=_as_float(result.get("baselineScore")),
        delta=_as_float(result.get("delta")),
        passed=result.get("passed") if isinstance(result.get("passed"), bool) else None,
        metric=str(result.get("metric") or "") or None,
        status=str(result.get("status") or "") or None,
        compare_id=str(result.get("compareId") or "") or None,
        synthetic=bool(result.get("synthetic")) if "synthetic" in result else None,
        error=str(result.get("error") or "") or None,
    )


def _as_float(value: object) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


async def _stage_version_dataset(
    db: AsyncSession,
    candidate: AIModelVersion,
    baseline: AIModelVersion,
) -> str | None:
    version_id = candidate.dataset_version_id or baseline.dataset_version_id
    if version_id is None:
        return None
    row = await db.get(DatasetVersion, version_id)
    if row is None or not row.storage_path:
        return None
    try:
        from ivap_vision.ai_core_train import _zip_dataset

        zip_path = await asyncio.to_thread(_zip_dataset, row.storage_path)
    except Exception:
        return None
    try:
        data = await asyncio.to_thread(zip_path.read_bytes)
    finally:
        zip_path.unlink(missing_ok=True)
    return await ai_core_registry.stage_dataset_zip(data)
