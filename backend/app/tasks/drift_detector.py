"""Background task: model drift detection via KL-divergence (Phase 1.4).

ทุก ``DRIFT_DETECTOR_INTERVAL_SECONDS`` (default 1 ชม.):
  1. สำหรับแต่ละ pipeline ที่ active — query ``Event.confidence`` 7 วันล่าสุด vs 30 วันล่าสุด
  2. สร้าง histogram 10 bin (0.0–1.0) — Laplace smoothing เพื่อกัน zero-prob
  3. คำนวณ KL-divergence: ``KL(P_recent || P_baseline)``
  4. ถ้า KL > ``DRIFT_KL_THRESHOLD`` (default 0.3) → INSERT ``model_drift_alerts`` + notify

KL-divergence implementation ใน-house (ไม่ depend scipy) — เพียงพอสำหรับ 10-bin histogram.
"""

from __future__ import annotations

import asyncio
import logging
import math
import os
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import selectinload

logger = logging.getLogger(__name__)


DRIFT_DETECTOR_ENABLED = os.environ.get("ENABLE_DRIFT_DETECTOR", "1") not in (
    "0",
    "false",
    "",
)
DRIFT_DETECTOR_INTERVAL_SECONDS = int(
    os.environ.get("DRIFT_DETECTOR_INTERVAL_SECONDS", "3600")
)
DRIFT_KL_THRESHOLD = float(os.environ.get("DRIFT_KL_THRESHOLD", "0.3"))
DRIFT_MIN_SAMPLES = int(os.environ.get("DRIFT_MIN_SAMPLES", "20"))


def _histogram_normalised(
    values: list[float], bins: int = 10, smoothing: float = 1e-3
) -> list[float]:
    if not values:
        return []
    counts = [0.0] * bins
    for v in values:
        if v is None:
            continue
        idx = min(bins - 1, max(0, int(float(v) * bins)))
        counts[idx] += 1.0
    total = sum(counts) + smoothing * bins
    return [(c + smoothing) / total for c in counts]


def kl_divergence(p: list[float], q: list[float]) -> float:
    if not p or not q or len(p) != len(q):
        return 0.0
    out = 0.0
    for pi, qi in zip(p, q, strict=True):
        if pi <= 0:
            continue
        if qi <= 0:
            qi = 1e-9
        out += pi * math.log(pi / qi)
    return out


async def _detect_for_pipeline(
    db, *, company_id: UUID, pipeline_id: UUID, ai_model_id: UUID | None
) -> None:
    from app.models.drift_alert import ALERT_CONFIDENCE_DRIFT, ModelDriftAlert
    from app.models.event import Event

    now = datetime.now(UTC)
    recent_start = now - timedelta(days=7)
    baseline_start = now - timedelta(days=30)

    recent_vals = (
        (
            await db.execute(
                select(Event.confidence).where(
                    Event.pipeline_id == pipeline_id,
                    Event.created_at >= recent_start,
                    Event.confidence.isnot(None),
                )
            )
        )
        .scalars()
        .all()
    )
    baseline_vals = (
        (
            await db.execute(
                select(Event.confidence).where(
                    Event.pipeline_id == pipeline_id,
                    Event.created_at >= baseline_start,
                    Event.created_at < recent_start,
                    Event.confidence.isnot(None),
                )
            )
        )
        .scalars()
        .all()
    )

    if len(recent_vals) < DRIFT_MIN_SAMPLES or len(baseline_vals) < DRIFT_MIN_SAMPLES:
        return

    p_recent = _histogram_normalised([float(v) for v in recent_vals])
    p_base = _histogram_normalised([float(v) for v in baseline_vals])
    kl = kl_divergence(p_recent, p_base)

    if kl <= DRIFT_KL_THRESHOLD:
        return

    alert = ModelDriftAlert(
        company_id=company_id,
        pipeline_id=pipeline_id,
        ai_model_id=ai_model_id,
        alert_type=ALERT_CONFIDENCE_DRIFT,
        metric="confidence",
        baseline_value=sum(float(v) for v in baseline_vals)
        / max(1, len(baseline_vals)),
        current_value=sum(float(v) for v in recent_vals) / max(1, len(recent_vals)),
        kl_divergence=float(kl),
        severity="warning" if kl < 0.6 else "critical",
        detail={
            "recent_n": len(recent_vals),
            "baseline_n": len(baseline_vals),
            "histogram_recent": p_recent,
            "histogram_baseline": p_base,
        },
    )
    db.add(alert)


async def _detect_once() -> None:
    from app.db.session import AsyncSessionLocal
    from app.models.vision import Pipeline

    async with AsyncSessionLocal() as db:
        full_pipes = (
            (
                await db.execute(
                    select(Pipeline)
                    .options(selectinload(Pipeline.camera))
                    .where(Pipeline.is_active.is_(True))
                )
            )
            .scalars()
            .all()
        )

        for pipe in full_pipes:
            camera = pipe.camera
            if camera is None:
                continue
            try:
                await _detect_for_pipeline(
                    db,
                    company_id=camera.company_id,
                    pipeline_id=pipe.id,
                    ai_model_id=pipe.model_id,
                )
            except Exception:
                logger.exception("drift detection failed for pipeline %s", pipe.id)
        await db.commit()


async def _loop() -> None:
    while True:
        try:
            await _detect_once()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("drift_detector loop error")
        await asyncio.sleep(DRIFT_DETECTOR_INTERVAL_SECONDS)


async def start_drift_detector() -> asyncio.Task | None:
    if not DRIFT_DETECTOR_ENABLED:
        logger.info("drift_detector disabled by ENABLE_DRIFT_DETECTOR")
        return None
    return asyncio.create_task(_loop(), name="drift_detector")
