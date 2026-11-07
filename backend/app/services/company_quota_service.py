"""Tenant quota checks and effective retention days (Enterprise P1)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, NotFoundException
from app.models.setting import CompanySetting
from app.models.tenant import Company
from app.models.vision import Camera, Pipeline


async def get_company_or_404(db: AsyncSession, company_id: UUID) -> Company:
    row = await db.execute(select(Company).where(Company.id == company_id))
    company = row.scalar_one_or_none()
    if company is None:
        raise NotFoundException(detail="Company not found")
    return company


async def assert_can_add_camera(db: AsyncSession, company_id: UUID) -> None:
    company = await get_company_or_404(db, company_id)
    if company.max_cameras is None:
        return
    count_row = await db.execute(
        select(func.count()).select_from(Camera).where(Camera.company_id == company_id)
    )
    current = int(count_row.scalar_one() or 0)
    if current >= company.max_cameras:
        raise BadRequestException(
            detail=f"Camera quota reached ({current}/{company.max_cameras}). "
            "Contact your administrator to increase limits.",
        )


async def assert_can_add_pipeline(db: AsyncSession, company_id: UUID) -> None:
    company = await get_company_or_404(db, company_id)
    if company.max_pipelines is None:
        return
    count_row = await db.execute(
        select(func.count())
        .select_from(Pipeline)
        .where(Pipeline.company_id == company_id)
    )
    current = int(count_row.scalar_one() or 0)
    if current >= company.max_pipelines:
        raise BadRequestException(
            detail=f"Pipeline quota reached ({current}/{company.max_pipelines}). "
            "Contact your administrator to increase limits.",
        )


async def assert_can_start_pipeline(db: AsyncSession, company_id: UUID) -> None:
    company = await get_company_or_404(db, company_id)
    limit = company.max_concurrent_running_pipelines
    count_row = await db.execute(
        select(func.count())
        .select_from(Pipeline)
        .where(
            Pipeline.company_id == company_id,
            Pipeline.status.in_(("running", "starting")),
        )
    )
    active = int(count_row.scalar_one() or 0)
    if active >= limit:
        raise BadRequestException(
            detail=f"Concurrent pipeline limit reached ({active}/{limit}) for this company. "
            "Stop a running pipeline or request a higher limit.",
        )
    # Soft/hard monthly usage quotas (camera-hours / events / inference).
    from app.services import usage_metering_service

    await usage_metering_service.assert_usage_quota_allows(db, company_id)


def _policy_int(policy: dict | None, key: str) -> int | None:
    if not policy or not isinstance(policy, dict):
        return None
    raw = policy.get(key)
    if raw is None:
        return None
    try:
        val = int(raw)
    except (TypeError, ValueError):
        return None
    return val if val > 0 else None


async def get_effective_retention_days(
    db: AsyncSession,
    company_id: UUID,
    *,
    kind: str,
    global_default: int,
) -> int:
    """Return retention days for ``kind`` (events|recordings|clips|snapshots|playground|exports|camera_streams|floor_plans)."""
    row = await db.execute(
        select(CompanySetting.retention_policy).where(
            CompanySetting.company_id == company_id
        )
    )
    policy = row.scalar_one_or_none()
    key_map = {
        "events": "events_days",
        "recordings": "recordings_days",
        "clips": "clips_days",
        "snapshots": "snapshots_days",
        "playground": "playground_days",
        "exports": "exports_days",
        "camera_streams": "camera_streams_days",
        "floor_plans": "floor_plans_days",
    }
    key = key_map.get(kind, "events_days")
    tenant_days = _policy_int(policy, key)
    if tenant_days is None:
        tenant_days = _policy_int(policy, "events_days")
    return tenant_days if tenant_days is not None else global_default
