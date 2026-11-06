"""Worker-side runner for ``model_evaluations`` (Phase 1.2).

Consumes ``ai_vision:evaluation_queue`` (Redis BLPOP) and runs Ultralytics
``model.val()`` against the chosen dataset. Persists:
  * ``metrics`` (mAP50, mAP50-95, precision, recall, F1)
  * ``per_class`` (per-class AP / P / R)
  * ``confusion_matrix`` (2D int array)
  * ``class_names``
  * ``artifact_dir`` → ``MODEL_ARTIFACTS_DIR/<eval_id>/`` (results.csv, PR curve PNGs)

Falls back gracefully when Ultralytics / weights are unavailable — useful for
CI smoke tests.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import traceback
from typing import Any
from uuid import UUID

import redis.asyncio as aioredis

from worker.config import get_worker_settings

logger = logging.getLogger(__name__)

EVALUATION_QUEUE_KEY = "ai_vision:evaluation_queue"
RESULT_PREFIX = "ai_vision:evaluation_result:"

MODEL_ARTIFACTS_DIR = os.environ.get("MODEL_ARTIFACTS_DIR", "/app/model_artifacts")


def _persist_artifacts(run_dir: str, dest_dir: str) -> None:
    """Best-effort copy of Ultralytics run outputs (PNGs, CSV) — never throws."""
    if not run_dir or not os.path.isdir(run_dir):
        return
    os.makedirs(dest_dir, exist_ok=True)
    keep = (
        "results.csv",
        "confusion_matrix.png",
        "confusion_matrix_normalized.png",
        "PR_curve.png",
        "F1_curve.png",
        "P_curve.png",
        "R_curve.png",
        "labels.jpg",
        "val_batch0_pred.jpg",
    )
    for name in keep:
        src = os.path.join(run_dir, name)
        if os.path.isfile(src):
            try:
                shutil.copy2(src, os.path.join(dest_dir, name))
            except Exception:
                logger.exception("Copy artifact failed: %s", src)


def _sync_run_yolo_eval(
    *,
    model_path: str,
    data_yaml: str,
    split: str,
    device: str | int,
    artifact_dir: str,
) -> dict[str, Any]:
    """Run ``model.val()`` and capture full metrics + artifacts."""
    from ultralytics import YOLO

    from worker.yolo_train_runner import extract_full_metrics

    model = YOLO(model_path)
    project = os.path.join(artifact_dir, "_run")
    os.makedirs(project, exist_ok=True)

    val_metrics = model.val(
        data=data_yaml,
        split=split if split in ("train", "val", "test") else "val",
        plots=True,
        verbose=False,
        device=device,
        project=project,
        name="eval",
        exist_ok=True,
    )
    full = extract_full_metrics(val_metrics)
    # Copy useful plots to artifact_dir root
    _persist_artifacts(os.path.join(project, "eval"), artifact_dir)
    return full


async def _mark_running(eval_id: UUID) -> None:
    from app.db.session import AsyncSessionLocal
    from app.services import model_evaluation_service

    async with AsyncSessionLocal() as db:
        await model_evaluation_service.mark_running(db, eval_id)


async def _mark_completed(
    eval_id: UUID, *, full: dict[str, Any], artifact_dir: str
) -> None:
    from app.db.session import AsyncSessionLocal
    from app.services import model_evaluation_service

    async with AsyncSessionLocal() as db:
        await model_evaluation_service.mark_completed(
            db,
            evaluation_id=eval_id,
            metrics=full.get("metrics") or {},
            per_class=full.get("per_class") or {},
            confusion_matrix=full.get("confusion_matrix"),
            class_names=full.get("class_names") or [],
            artifact_dir=artifact_dir,
        )


async def _mark_failed(eval_id: UUID, *, message: str) -> None:
    from app.db.session import AsyncSessionLocal
    from app.services import model_evaluation_service

    async with AsyncSessionLocal() as db:
        await model_evaluation_service.mark_failed(
            db, evaluation_id=eval_id, error_message=message
        )


async def _run_one_evaluation(task: dict[str, Any]) -> None:
    eval_id_raw = task.get("evaluation_id")
    try:
        eval_id = UUID(str(eval_id_raw))
    except ValueError:
        logger.error("Invalid evaluation_id: %s", eval_id_raw)
        return

    model_path = task.get("model_path") or ""
    model_type = (task.get("model_type") or "").lower()
    storage_path = task.get("dataset_storage_path") or ""
    split = task.get("split") or "val"

    if not model_path or not os.path.isfile(model_path):
        await _mark_failed(eval_id, message=f"model file not found: {model_path}")
        return

    if model_type not in ("yolov8", "yolo", "object_detection", "yolov8_pose"):
        await _mark_failed(
            eval_id,
            message=f"unsupported model_type for evaluation: {model_type} (Phase 1.2 covers YOLO; face is Phase 1.2b)",
        )
        return

    # Find data.yaml
    from worker.yolo_train_runner import find_data_yaml

    yaml_path = find_data_yaml(storage_path)
    if not yaml_path:
        await _mark_failed(eval_id, message=f"data.yaml not found under {storage_path}")
        return

    artifact_dir = os.path.join(MODEL_ARTIFACTS_DIR, str(eval_id))
    os.makedirs(artifact_dir, exist_ok=True)

    settings = get_worker_settings()
    device: str | int = settings.WORKER_DEVICE or "cpu"

    await _mark_running(eval_id)

    try:
        full = await asyncio.to_thread(
            _sync_run_yolo_eval,
            model_path=model_path,
            data_yaml=yaml_path,
            split=split,
            device=device,
            artifact_dir=artifact_dir,
        )
        await _mark_completed(eval_id, full=full, artifact_dir=artifact_dir)
        logger.info(
            "Evaluation %s completed (%s metrics)",
            eval_id,
            len(full.get("metrics") or {}),
        )
    except Exception as exc:
        tb = traceback.format_exc()
        msg = f"{type(exc).__name__}: {exc}\n{tb}"[:8000]
        await _mark_failed(eval_id, message=msg)
        logger.exception("Evaluation %s failed", eval_id)


async def consume_evaluations(redis_client: aioredis.Redis) -> None:
    """Background loop for evaluation tasks. Mirrors ``process_tasks`` pattern."""
    logger.info("Evaluation consumer listening on %s", EVALUATION_QUEUE_KEY)
    while True:
        try:
            result = await redis_client.blpop(EVALUATION_QUEUE_KEY, timeout=1)
            if result is None:
                continue
            _, raw = result
            payload = raw.decode() if isinstance(raw, bytes) else raw
            try:
                task = json.loads(payload)
            except json.JSONDecodeError:
                logger.error("Invalid JSON in evaluation_queue: %s", payload[:200])
                continue
            if task.get("action") != "evaluate":
                continue
            await _run_one_evaluation(task)
        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("Error in evaluation consumer")
            await asyncio.sleep(1)
