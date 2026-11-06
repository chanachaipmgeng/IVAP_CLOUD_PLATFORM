"""Phase 4.4 — shadow/challenger model A/B utilities.

The worker calls :func:`record_shadow_detections` whenever a frame has both
primary and shadow predictions; the API surfaces aggregate metrics through
:func:`get_shadow_comparison_summary` and promotes a winning shadow model with
:func:`promote_shadow_model`.
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, NotFoundException
from app.models.vision import Pipeline, ShadowDetection

logger = logging.getLogger(__name__)


def _bbox_iou(box_a: list[float], box_b: list[float]) -> float:
    if len(box_a) != 4 or len(box_b) != 4:
        return 0.0
    ax1, ay1, aw, ah = [float(v) for v in box_a]
    bx1, by1, bw, bh = [float(v) for v in box_b]
    ax2 = ax1 + aw
    ay2 = ay1 + ah
    bx2 = bx1 + bw
    by2 = by1 + bh
    ix1 = max(ax1, bx1)
    iy1 = max(ay1, by1)
    ix2 = min(ax2, bx2)
    iy2 = min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    union = aw * ah + bw * bh - inter
    if union <= 0:
        return 0.0
    return inter / union


def compute_pairwise_iou(
    primary: list[dict[str, Any]], shadow: list[dict[str, Any]]
) -> float:
    """Best-match IoU across primary vs shadow detection lists.

    Returns the average of the best-matching IoU per primary detection
    (matched 1:1 greedy). 0.0 when either side is empty.
    """
    if not primary or not shadow:
        return 0.0
    used_shadow: set[int] = set()
    scores: list[float] = []
    for pdet in primary:
        pbox = pdet.get("bbox") or []
        best = 0.0
        best_idx = -1
        for j, sdet in enumerate(shadow):
            if j in used_shadow:
                continue
            iou = _bbox_iou(pbox, sdet.get("bbox") or [])
            if iou > best:
                best = iou
                best_idx = j
        if best_idx >= 0:
            used_shadow.add(best_idx)
        scores.append(best)
    return sum(scores) / max(len(scores), 1)


async def record_shadow_detections(
    db: AsyncSession,
    *,
    pipeline_id: UUID,
    primary_dets: list[dict[str, Any]],
    shadow_dets: list[dict[str, Any]],
    shadow_model_id: UUID | None,
) -> ShadowDetection:
    row = ShadowDetection(
        pipeline_id=pipeline_id,
        primary_dets={"items": primary_dets},
        shadow_dets={"items": shadow_dets},
        agreement_iou=compute_pairwise_iou(primary_dets, shadow_dets),
        shadow_model_id=shadow_model_id,
    )
    db.add(row)
    await db.flush()
    return row


async def get_shadow_comparison_summary(
    db: AsyncSession, *, pipeline_id: UUID
) -> dict[str, Any]:
    """Aggregate summary for the A/B comparison dashboard."""
    total = (
        await db.scalar(
            select(func.count(ShadowDetection.id)).where(
                ShadowDetection.pipeline_id == pipeline_id
            )
        )
        or 0
    )
    avg_iou = await db.scalar(
        select(func.avg(ShadowDetection.agreement_iou)).where(
            ShadowDetection.pipeline_id == pipeline_id
        )
    )
    rows = await db.execute(
        select(ShadowDetection.primary_dets, ShadowDetection.shadow_dets)
        .where(ShadowDetection.pipeline_id == pipeline_id)
        .limit(1000)
    )
    primary_only = 0
    shadow_only = 0
    both = 0
    for pdets, sdets in rows.all():
        p = (pdets or {}).get("items") or []
        s = (sdets or {}).get("items") or []
        if p and not s:
            primary_only += 1
        elif s and not p:
            shadow_only += 1
        elif p and s:
            both += 1
    return {
        "pipeline_id": str(pipeline_id),
        "total_frames": int(total),
        "average_iou": float(avg_iou) if avg_iou is not None else None,
        "primary_only_frames": primary_only,
        "shadow_only_frames": shadow_only,
        "agreement_frames": both,
    }


def evaluate_promotion_gate(
    policy: dict[str, Any],
    *,
    primary_metrics: dict[str, Any],
    shadow_metrics: dict[str, Any],
    agreement_summary: dict[str, Any],
) -> tuple[bool, list[str]]:
    """Phase 4.5 — return ``(passed, reasons)`` for the given gate ``policy``.

    Supported policy keys (all optional, applied as AND):
      * ``min_map50_delta``        — shadow.mAP50 - primary.mAP50 must exceed
      * ``max_false_positive_rate`` — shadow.fp_rate must be <= this
      * ``min_agreement_iou``      — average IoU on paired frames must be >=
      * ``min_total_frames``       — minimum sample size before allowing pass

    Reasons describe each rule's outcome, useful for surfacing in the UI.
    """
    reasons: list[str] = []
    passed = True

    def _check(rule: str, ok: bool, detail: str) -> None:
        nonlocal passed
        reasons.append(f"[{'OK' if ok else 'FAIL'}] {rule}: {detail}")
        if not ok:
            passed = False

    if "min_total_frames" in policy:
        threshold = float(policy["min_total_frames"])
        total = float(agreement_summary.get("total_frames") or 0)
        _check(
            "min_total_frames", total >= threshold, f"{total:.0f} >= {threshold:.0f}"
        )

    if "min_map50_delta" in policy:
        threshold = float(policy["min_map50_delta"])
        primary = float(primary_metrics.get("mAP50") or 0)
        shadow = float(shadow_metrics.get("mAP50") or 0)
        delta = shadow - primary
        _check(
            "min_map50_delta",
            delta >= threshold,
            f"shadow {shadow:.3f} - primary {primary:.3f} = {delta:+.3f} (need >= {threshold:+.3f})",
        )

    if "max_false_positive_rate" in policy:
        threshold = float(policy["max_false_positive_rate"])
        fp = float(shadow_metrics.get("fp_rate") or 0)
        _check(
            "max_false_positive_rate", fp <= threshold, f"{fp:.3f} <= {threshold:.3f}"
        )

    if "min_agreement_iou" in policy:
        threshold = float(policy["min_agreement_iou"])
        avg_iou = float(agreement_summary.get("average_iou") or 0)
        _check(
            "min_agreement_iou",
            avg_iou >= threshold,
            f"{avg_iou:.3f} >= {threshold:.3f}",
        )

    return passed, reasons


async def promote_shadow_model(
    db: AsyncSession,
    *,
    pipeline_id: UUID,
    company_id: UUID | None,
) -> Pipeline:
    """Atomic swap — make ``shadow_model_id`` the new ``model_id`` for ``pipeline_id``.

    Clears the shadow assignment so the pipeline returns to single-model mode
    after promotion. Caller is responsible for ensuring agreement / gate
    thresholds before invoking this.
    """
    pipeline = await db.scalar(
        select(Pipeline).where(Pipeline.id == pipeline_id)  # noqa: company-id
    )
    if pipeline is None:
        raise NotFoundException(detail="pipeline_not_found")
    if not pipeline.shadow_model_id:
        raise BadRequestException(detail="pipeline_has_no_shadow_model")
    pipeline.model_id = pipeline.shadow_model_id
    pipeline.shadow_model_id = None
    await db.flush()
    await db.refresh(pipeline)
    logger.info(
        "Promoted shadow model on pipeline %s → new primary %s",
        pipeline_id,
        pipeline.model_id,
    )
    return pipeline
