"""Daily usage rollups (camera-hours, inference, events) + soft/hard quota checks.

Writable from event ingest and a leader-gated camera-hours sampler. Quotas live
on ``Company.usage_quotas``::

    {
      "soft": {"camera_hours_month": N, "events_month": N, "inference_month": N},
      "hard": {"camera_hours_month": N, "events_month": N, "inference_month": N}
    }

Hard exceed → block (pipeline start / feature gates). Soft exceed → warn only.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, NotFoundException
from app.db.session import AsyncSessionLocal
from app.models.tenant import Company
from app.models.usage import UsageDailyRollup
from app.models.vision import Pipeline

logger = logging.getLogger(__name__)

Clock = Callable[[], datetime]

SAMPLE_INTERVAL_SECONDS = 300  # 5 minutes → camera-hours += running_cameras * (5/60)
QUOTA_METRICS = ("camera_hours_month", "events_month", "inference_month")


def utc_now() -> datetime:
    return datetime.now(UTC)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def month_bounds(now: datetime) -> tuple[date, date]:
    now = _as_utc(now)
    start = date(now.year, now.month, 1)
    if now.month == 12:
        end = date(now.year + 1, 1, 1) - timedelta(days=1)
    else:
        end = date(now.year, now.month + 1, 1) - timedelta(days=1)
    return start, end


def normalize_usage_quotas(raw: dict[str, Any] | None) -> dict[str, dict[str, int]]:
    soft: dict[str, int] = {}
    hard: dict[str, int] = {}
    if isinstance(raw, dict):
        for tier_name, bucket in (("soft", soft), ("hard", hard)):
            src = raw.get(tier_name)
            if not isinstance(src, dict):
                continue
            for key in QUOTA_METRICS:
                val = src.get(key)
                if val is None:
                    continue
                try:
                    n = int(val)
                except (TypeError, ValueError):
                    continue
                if n > 0:
                    bucket[key] = n
    return {"soft": soft, "hard": hard}


async def _get_or_create_rollup(
    db: AsyncSession,
    company_id: UUID,
    usage_date: date,
) -> UsageDailyRollup:
    result = await db.execute(
        select(UsageDailyRollup).where(
            UsageDailyRollup.company_id == company_id,
            UsageDailyRollup.usage_date == usage_date,
        )
    )
    row = result.scalar_one_or_none()
    if row is not None:
        return row
    row = UsageDailyRollup(
        id=uuid4(),
        company_id=company_id,
        usage_date=usage_date,
        camera_hours=0.0,
        inference_count=0,
        event_count=0,
    )
    db.add(row)
    await db.flush()
    return row


async def record_events(
    db: AsyncSession,
    company_id: UUID,
    count: int = 1,
    *,
    clock: Clock | None = None,
    also_inference: bool = True,
) -> UsageDailyRollup:
    """Bump event (and optionally inference) counters for today."""
    if count <= 0:
        raise BadRequestException(detail="count must be positive")
    now = _as_utc((clock or utc_now)())
    row = await _get_or_create_rollup(db, company_id, now.date())
    row.event_count = int(row.event_count or 0) + count
    if also_inference:
        row.inference_count = int(row.inference_count or 0) + count
    await db.flush()
    return row


async def record_inference(
    db: AsyncSession,
    company_id: UUID,
    count: int = 1,
    *,
    clock: Clock | None = None,
) -> UsageDailyRollup:
    if count <= 0:
        raise BadRequestException(detail="count must be positive")
    now = _as_utc((clock or utc_now)())
    row = await _get_or_create_rollup(db, company_id, now.date())
    row.inference_count = int(row.inference_count or 0) + count
    await db.flush()
    return row


async def record_camera_hours(
    db: AsyncSession,
    company_id: UUID,
    hours: float,
    *,
    clock: Clock | None = None,
) -> UsageDailyRollup:
    if hours <= 0:
        raise BadRequestException(detail="hours must be positive")
    now = _as_utc((clock or utc_now)())
    row = await _get_or_create_rollup(db, company_id, now.date())
    row.camera_hours = float(row.camera_hours or 0.0) + float(hours)
    await db.flush()
    return row


async def get_month_totals(
    db: AsyncSession,
    company_id: UUID,
    *,
    clock: Clock | None = None,
) -> dict[str, Any]:
    now = _as_utc((clock or utc_now)())
    start, end = month_bounds(now)
    result = await db.execute(
        select(
            func.coalesce(func.sum(UsageDailyRollup.camera_hours), 0.0),
            func.coalesce(func.sum(UsageDailyRollup.inference_count), 0),
            func.coalesce(func.sum(UsageDailyRollup.event_count), 0),
        ).where(
            UsageDailyRollup.company_id == company_id,
            UsageDailyRollup.usage_date >= start,
            UsageDailyRollup.usage_date <= end,
        )
    )
    cam_h, inf, ev = result.one()
    return {
        "camera_hours_month": float(cam_h or 0.0),
        "inference_month": int(inf or 0),
        "events_month": int(ev or 0),
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
    }


async def list_daily_usage(
    db: AsyncSession,
    company_id: UUID,
    *,
    start: date | None = None,
    end: date | None = None,
    limit: int = 62,
) -> list[UsageDailyRollup]:
    query = select(UsageDailyRollup).where(UsageDailyRollup.company_id == company_id)
    if start is not None:
        query = query.where(UsageDailyRollup.usage_date >= start)
    if end is not None:
        query = query.where(UsageDailyRollup.usage_date <= end)
    result = await db.execute(
        query.order_by(UsageDailyRollup.usage_date.desc()).limit(limit)
    )
    return list(result.scalars().all())


@dataclass
class UsageQuotaVerdict:
    allowed: bool
    soft_exceeded: list[str] = field(default_factory=list)
    hard_exceeded: list[str] = field(default_factory=list)
    usage: dict[str, Any] = field(default_factory=dict)
    soft_limits: dict[str, int] = field(default_factory=dict)
    hard_limits: dict[str, int] = field(default_factory=dict)
    plan_tier: str | None = None


async def check_usage_quotas(
    db: AsyncSession,
    company_id: UUID,
    *,
    clock: Clock | None = None,
) -> UsageQuotaVerdict:
    result = await db.execute(select(Company).where(Company.id == company_id))
    company = result.scalar_one_or_none()
    if company is None:
        raise NotFoundException(detail="Company not found")
    quotas = normalize_usage_quotas(
        company.usage_quotas if isinstance(company.usage_quotas, dict) else None
    )
    usage = await get_month_totals(db, company_id, clock=clock)
    soft_hit: list[str] = []
    hard_hit: list[str] = []
    for key in QUOTA_METRICS:
        used = float(usage.get(key, 0) or 0)
        soft_lim = quotas["soft"].get(key)
        hard_lim = quotas["hard"].get(key)
        if soft_lim is not None and used >= soft_lim:
            soft_hit.append(key)
        if hard_lim is not None and used >= hard_lim:
            hard_hit.append(key)
    return UsageQuotaVerdict(
        allowed=not hard_hit,
        soft_exceeded=soft_hit,
        hard_exceeded=hard_hit,
        usage=usage,
        soft_limits=quotas["soft"],
        hard_limits=quotas["hard"],
        plan_tier=company.plan_tier,
    )


async def assert_usage_quota_allows(
    db: AsyncSession,
    company_id: UUID,
    *,
    clock: Clock | None = None,
) -> UsageQuotaVerdict:
    """Raise when any hard monthly quota is exceeded (soft is advisory only)."""
    verdict = await check_usage_quotas(db, company_id, clock=clock)
    if not verdict.allowed:
        raise BadRequestException(
            detail=(
                "Usage hard quota exceeded "
                f"({', '.join(verdict.hard_exceeded)}). "
                "Contact your administrator to increase limits."
            ),
        )
    return verdict


async def set_usage_quotas(
    db: AsyncSession,
    company_id: UUID,
    quotas: dict[str, Any],
) -> Company:
    result = await db.execute(select(Company).where(Company.id == company_id))
    company = result.scalar_one_or_none()
    if company is None:
        raise NotFoundException(detail="Company not found")
    company.usage_quotas = normalize_usage_quotas(quotas)
    await db.flush()
    await db.refresh(company)
    return company


async def build_quota_dashboard(
    db: AsyncSession,
    company_id: UUID,
    *,
    clock: Clock | None = None,
) -> dict[str, Any]:
    verdict = await check_usage_quotas(db, company_id, clock=clock)
    metrics: list[dict[str, Any]] = []
    for key in QUOTA_METRICS:
        used = float(verdict.usage.get(key, 0) or 0)
        soft = verdict.soft_limits.get(key)
        hard = verdict.hard_limits.get(key)
        metrics.append(
            {
                "metric": key,
                "used": used,
                "soft_limit": soft,
                "hard_limit": hard,
                "soft_exceeded": key in verdict.soft_exceeded,
                "hard_exceeded": key in verdict.hard_exceeded,
            }
        )
    return {
        "company_id": company_id,
        "plan_tier": verdict.plan_tier,
        "allowed": verdict.allowed,
        "soft_exceeded": verdict.soft_exceeded,
        "hard_exceeded": verdict.hard_exceeded,
        "period_start": verdict.usage.get("period_start"),
        "period_end": verdict.usage.get("period_end"),
        "metrics": metrics,
        "usage": {
            k: verdict.usage[k]
            for k in ("camera_hours_month", "events_month", "inference_month")
            if k in verdict.usage
        },
        "soft_limits": verdict.soft_limits,
        "hard_limits": verdict.hard_limits,
    }


async def sample_running_camera_hours(
    db: AsyncSession,
    *,
    interval_seconds: int = SAMPLE_INTERVAL_SECONDS,
    clock: Clock | None = None,
) -> int:
    """Credit ``running_cameras * (interval/3600)`` hours per company.

    Called from the leader-gated sampler; returns number of companies touched.
    """
    hours = float(interval_seconds) / 3600.0
    if hours <= 0:
        return 0
    result = await db.execute(
        select(Pipeline.company_id, func.count(func.distinct(Pipeline.camera_id)))
        .where(Pipeline.status.in_(("running", "starting")))
        .group_by(Pipeline.company_id)
    )
    touched = 0
    for company_id, cam_count in result.all():
        n = int(cam_count or 0)
        if n <= 0 or company_id is None:
            continue
        await record_camera_hours(db, company_id, hours * n, clock=clock)
        touched += 1
    return touched


async def _camera_hours_loop(interval_seconds: int = SAMPLE_INTERVAL_SECONDS) -> None:
    while True:
        try:
            async with AsyncSessionLocal() as db:
                touched = await sample_running_camera_hours(
                    db, interval_seconds=interval_seconds
                )
                await db.commit()
                if touched:
                    logger.debug("Camera-hours sample credited %d companies", touched)
        except asyncio.CancelledError:
            logger.info("Camera-hours sampler cancelled")
            raise
        except Exception:
            logger.exception("Camera-hours sampler failed")
        try:
            await asyncio.sleep(interval_seconds)
        except asyncio.CancelledError:
            logger.info("Camera-hours sampler cancelled (during sleep)")
            raise


async def start_camera_hours_sampler() -> asyncio.Task:
    """Leader-gated entry: accumulate camera-hours from running pipelines."""
    return asyncio.create_task(_camera_hours_loop(), name="usage-camera-hours-sampler")
