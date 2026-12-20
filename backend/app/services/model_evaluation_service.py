"""Service for queuing + listing model evaluations.

Phase 1.2 — เก็บ per-class metrics + confusion matrix แยกออกจาก ``training_jobs.metrics``.

ลำดับงาน:
  1. ``create_evaluation()`` แทรกแถวสถานะ ``queued`` ลง DB และ ``RPUSH`` ลง Redis
     คิว ``ai_vision:evaluation_queue`` ให้ inference worker (หรือ dedicated worker)
     consume — worker จะรัน ``model.val()`` (Ultralytics) แล้วเขียนผลกลับ.
  2. Worker อัปเดต status ``running`` → ``completed`` หรือ ``failed``
     และเขียน ``metrics`` / ``per_class`` / ``confusion_matrix`` / ``artifact_dir``.
  3. ``create_evaluation_from_training_promote()`` — คัดลอกผล val จาก ``training_jobs.metrics``
     ตอน promote (สถานะ ``completed`` ทันที ไม่เข้าคิว worker).
"""

from __future__ import annotations

import json
import logging
import os
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import redis.asyncio as aioredis
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.ai_studio import Dataset, DatasetVersion, TrainingJob
from app.models.model_evaluation import ModelEvaluation
from app.models.vision import AIModel

logger = logging.getLogger(__name__)

EVALUATION_QUEUE_KEY = "ai_vision:evaluation_queue"
EVALUATION_RESULT_PREFIX = "ai_vision:evaluation_result:"

# Keys copied from ``training_jobs.metrics`` into ``AIModel.config.metrics`` and evaluations.
TRAINING_JOB_SCALAR_METRIC_KEYS = frozenset(
    {
        "metrics/mAP50(B)",
        "metrics/mAP50-95(B)",
        "metrics/precision(B)",
        "metrics/recall(B)",
        "mAP50",
        "mAP50-95",
        "precision",
        "recall",
        "fitness",
    }
)


def split_training_job_metrics(
    job_metrics: dict[str, Any] | None,
) -> dict[str, Any]:
    """Split ``training_jobs.metrics`` into evaluation column payloads."""
    raw = job_metrics or {}
    scalar = {
        k: v
        for k, v in raw.items()
        if isinstance(v, (int, float, str, bool))
        and k in TRAINING_JOB_SCALAR_METRIC_KEYS
    }
    per_class = raw.get("__per_class__")
    if not isinstance(per_class, dict):
        per_class = None

    confusion_matrix = raw.get("__confusion_matrix__")
    if not isinstance(confusion_matrix, list):
        confusion_matrix = None

    class_names_raw = raw.get("__class_names__")
    names_list: list[str] | None = None
    if isinstance(class_names_raw, list):
        names_list = [str(x) for x in class_names_raw]
    elif isinstance(class_names_raw, dict) and isinstance(
        class_names_raw.get("names"), list
    ):
        names_list = [str(x) for x in class_names_raw["names"]]

    return {
        "metrics": scalar or None,
        "per_class": per_class,
        "confusion_matrix": confusion_matrix,
        "class_names": names_list,
    }


def training_val_artifact_dir(job_id: UUID) -> str:
    """Ultralytics val run folder written by ``yolo_train_runner`` (``{hex}_val``)."""
    root = os.path.abspath(get_settings().MODELS_DIR)
    return os.path.join(root, "_train_runs", f"{job_id.hex}_val")


async def create_evaluation_from_training_promote(
    db: AsyncSession,
    *,
    company_id: UUID,
    ai_model_id: UUID,
    job: TrainingJob,
) -> ModelEvaluation | None:
    """Persist validation metrics from a completed training job (no Redis queue)."""
    parts = split_training_job_metrics(job.metrics)
    if not any(
        (
            parts["metrics"],
            parts["per_class"],
            parts["confusion_matrix"],
            parts["class_names"],
        )
    ):
        return None

    now = datetime.now(UTC)
    completed = job.completed_at or now
    row = ModelEvaluation(
        company_id=company_id,
        ai_model_id=ai_model_id,
        training_job_id=job.id,
        dataset_id=job.dataset_id,
        dataset_version_id=job.dataset_version_id,
        split="val",
        status="completed",
        metrics=parts["metrics"],
        per_class=parts["per_class"],
        confusion_matrix=(
            {"matrix": parts["confusion_matrix"]}
            if parts["confusion_matrix"] is not None
            else None
        ),
        class_names=(
            {"names": parts["class_names"]}
            if parts["class_names"] is not None
            else None
        ),
        artifact_dir=training_val_artifact_dir(job.id),
        notes="Validation metrics snapshot from training promote",
        started_at=job.started_at or completed,
        completed_at=completed,
    )
    db.add(row)
    await db.flush()
    return row


async def create_evaluation(
    db: AsyncSession,
    *,
    company_id: UUID,
    ai_model_id: UUID,
    dataset_id: UUID,
    split: str = "val",
    dataset_version_id: UUID | None = None,
    notes: str | None = None,
    evaluator_user_id: UUID | None = None,
    training_job_id: UUID | None = None,
    redis: aioredis.Redis | None = None,
) -> ModelEvaluation:
    """Insert ``ModelEvaluation`` row + enqueue Redis task for worker."""

    # Validate references belong to tenant (defence-in-depth)
    model = await db.scalar(
        select(AIModel).where(
            AIModel.id == ai_model_id, AIModel.company_id == company_id
        )
    )
    if model is None:
        raise ValueError("ai_model_not_found_in_tenant")

    dataset = await db.scalar(
        select(Dataset).where(
            Dataset.id == dataset_id, Dataset.company_id == company_id
        )
    )
    if dataset is None:
        raise ValueError("dataset_not_found_in_tenant")

    storage_path = dataset.storage_path
    if dataset_version_id is not None:
        version = await db.scalar(
            select(DatasetVersion).where(
                DatasetVersion.id == dataset_version_id,
                DatasetVersion.dataset_id == dataset.id,
            )
        )
        if version is None:
            raise ValueError("dataset_version_not_found")
        storage_path = version.storage_path

    row = ModelEvaluation(
        company_id=company_id,
        ai_model_id=ai_model_id,
        training_job_id=training_job_id,
        dataset_id=dataset_id,
        dataset_version_id=dataset_version_id,
        split=split,
        status="queued",
        notes=notes,
        evaluator_user_id=evaluator_user_id,
    )
    db.add(row)
    await db.flush()
    await db.commit()
    await db.refresh(row)

    # Enqueue background work
    if redis is not None:
        payload = {
            "action": "evaluate",
            "evaluation_id": str(row.id),
            "company_id": str(company_id),
            "ai_model_id": str(ai_model_id),
            "dataset_id": str(dataset_id),
            "dataset_version_id": str(dataset_version_id)
            if dataset_version_id
            else None,
            "model_path": model.file_path,
            "model_type": model.model_type,
            "dataset_storage_path": storage_path,
            "split": split,
        }
        try:
            await redis.rpush(EVALUATION_QUEUE_KEY, json.dumps(payload))
        except Exception:
            logger.exception("Failed to enqueue evaluation %s", row.id)

    return row


async def list_evaluations(
    db: AsyncSession,
    *,
    company_id: UUID,
    ai_model_id: UUID | None = None,
    dataset_id: UUID | None = None,
    status: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[ModelEvaluation], int]:
    base = select(ModelEvaluation).where(ModelEvaluation.company_id == company_id)
    if ai_model_id:
        base = base.where(ModelEvaluation.ai_model_id == ai_model_id)
    if dataset_id:
        base = base.where(ModelEvaluation.dataset_id == dataset_id)
    if status:
        base = base.where(ModelEvaluation.status == status)

    total = await db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = (
        (
            await db.execute(
                base.order_by(desc(ModelEvaluation.created_at))
                .offset(skip)
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return list(rows), int(total)


async def get_evaluation(
    db: AsyncSession, *, company_id: UUID, evaluation_id: UUID
) -> ModelEvaluation | None:
    return await db.scalar(
        select(ModelEvaluation).where(
            ModelEvaluation.id == evaluation_id,
            ModelEvaluation.company_id == company_id,
        )
    )


async def mark_running(db: AsyncSession, evaluation_id: UUID) -> None:
    row = await db.scalar(
        select(ModelEvaluation).where(ModelEvaluation.id == evaluation_id)
    )
    if row is None:
        return
    row.status = "running"
    row.started_at = datetime.now(UTC)
    await db.commit()


async def mark_completed(
    db: AsyncSession,
    *,
    evaluation_id: UUID,
    metrics: dict[str, Any],
    per_class: dict[str, Any] | None = None,
    confusion_matrix: list[list[int]] | None = None,
    class_names: list[str] | None = None,
    artifact_dir: str | None = None,
) -> None:
    row = await db.scalar(
        select(ModelEvaluation).where(ModelEvaluation.id == evaluation_id)
    )
    if row is None:
        return
    row.status = "completed"
    row.metrics = metrics
    row.per_class = per_class
    row.confusion_matrix = (
        {"matrix": confusion_matrix} if confusion_matrix is not None else None
    )
    row.class_names = {"names": class_names} if class_names is not None else None
    row.artifact_dir = artifact_dir
    row.completed_at = datetime.now(UTC)
    row.error_message = None
    await db.commit()


async def mark_failed(
    db: AsyncSession, *, evaluation_id: UUID, error_message: str
) -> None:
    row = await db.scalar(
        select(ModelEvaluation).where(ModelEvaluation.id == evaluation_id)
    )
    if row is None:
        return
    row.status = "failed"
    row.error_message = error_message[:4000]
    row.completed_at = datetime.now(UTC)
    await db.commit()
