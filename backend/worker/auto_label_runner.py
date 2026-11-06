"""Worker-side runner for dataset auto-labeling (Phase 3.8).

Consumes ``ai_vision:auto_label_queue`` (Redis BLPOP) — runs a chosen YOLO
model in batch over each ``DatasetImage`` row that has no annotation yet, then
writes:
  * YOLO-format ``.txt`` next to the image (``{class_id} {x} {y} {w} {h}`` normalized)
  * ``DatasetImage.annotations`` JSONB (single source of truth in DB)

Task payload (JSON):
  {
    "action": "auto_label",
    "job_id": "<uuid>",
    "dataset_id": "<uuid>",
    "company_id": "<uuid>",
    "ai_model_id": "<uuid>",
    "model_path": "/app/models_store/...",
    "model_type": "yolov8",
    "confidence_threshold": 0.35
  }
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import Any
from uuid import UUID

import redis.asyncio as aioredis

from worker.config import get_worker_settings

logger = logging.getLogger(__name__)

AUTO_LABEL_QUEUE_KEY = "ai_vision:auto_label_queue"
PROGRESS_PREFIX = "ai_vision:auto_label_progress:"


async def _set_progress(
    redis_client: aioredis.Redis, job_id: str, payload: dict[str, Any]
) -> None:
    try:
        await redis_client.set(PROGRESS_PREFIX + job_id, json.dumps(payload), ex=3600)
    except Exception:
        logger.exception("Failed to set auto-label progress")


def _write_yolo_txt(
    image_path: str, dets: list[dict[str, Any]], class_to_id: dict[str, int]
) -> int:
    """Write YOLO-format ``.txt`` next to ``image_path`` from detections.

    Returns the number of labels written. ``dets`` items expected to have
    ``label`` and ``bbox`` (x1,y1,x2,y2 — already normalized 0-1).
    """
    txt_path = os.path.splitext(image_path)[0] + ".txt"
    lines: list[str] = []
    for det in dets:
        label = str(det.get("label") or "")
        if not label:
            continue
        cls_id = class_to_id.get(label)
        if cls_id is None:
            cls_id = len(class_to_id)
            class_to_id[label] = cls_id
        bbox = det.get("bbox")
        if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
            continue
        try:
            x1, y1, x2, y2 = [float(v) for v in bbox]
        except Exception:
            continue
        cx = max(0.0, min(1.0, (x1 + x2) / 2.0))
        cy = max(0.0, min(1.0, (y1 + y2) / 2.0))
        w = max(0.0, min(1.0, x2 - x1))
        h = max(0.0, min(1.0, y2 - y1))
        lines.append(f"{cls_id} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
    try:
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    except Exception:
        logger.exception("Failed to write %s", txt_path)
        return 0
    return len(lines)


async def _process_one_job(task: dict[str, Any], redis_client: aioredis.Redis) -> None:
    import cv2
    from sqlalchemy import select

    from app.db.session import AsyncSessionLocal
    from app.models.ai_studio import DatasetImage

    job_id = str(task.get("job_id") or "")
    dataset_id_raw = task.get("dataset_id")
    model_path = task.get("model_path") or ""
    confidence_threshold = float(task.get("confidence_threshold") or 0.35)

    if not job_id or not dataset_id_raw:
        return
    try:
        dataset_id = UUID(str(dataset_id_raw))
    except ValueError:
        return
    if not model_path or not os.path.isfile(model_path):
        await _set_progress(
            redis_client,
            job_id,
            {
                "job_id": job_id,
                "status": "failed",
                "error": f"model file not found: {model_path}",
            },
        )
        return

    settings = get_worker_settings()
    device = settings.WORKER_DEVICE or "cpu"

    try:
        from ultralytics import YOLO

        model = YOLO(model_path)
    except Exception as exc:
        await _set_progress(
            redis_client,
            job_id,
            {"job_id": job_id, "status": "failed", "error": f"yolo load failed: {exc}"},
        )
        return

    # Class names from model
    names = getattr(model, "names", None)
    if isinstance(names, dict):
        class_to_id = {str(v): int(k) for k, v in names.items()}
    elif isinstance(names, (list, tuple)):
        class_to_id = {str(v): i for i, v in enumerate(names)}
    else:
        class_to_id = {}

    async with AsyncSessionLocal() as db:
        rows = (
            (
                await db.execute(
                    select(DatasetImage).where(
                        DatasetImage.dataset_id == dataset_id,
                        DatasetImage.annotations.is_(None),
                    )
                )
            )
            .scalars()
            .all()
        )

    total = len(rows)
    done = 0
    labeled = 0
    await _set_progress(
        redis_client,
        job_id,
        {
            "job_id": job_id,
            "status": "running",
            "total": total,
            "done": 0,
            "labeled": 0,
        },
    )

    for row in rows:
        path = row.file_path
        if not path or not os.path.isfile(path):
            done += 1
            continue
        try:
            img = cv2.imread(path)
            if img is None:
                done += 1
                continue
            h, w = img.shape[:2]
            results = model.predict(
                img, conf=confidence_threshold, device=device, verbose=False
            )
            dets: list[dict[str, Any]] = []
            for r in results or []:
                boxes = getattr(r, "boxes", None)
                if boxes is None:
                    continue
                xyxy = (
                    boxes.xyxy.cpu().numpy()
                    if hasattr(boxes.xyxy, "cpu")
                    else boxes.xyxy
                )
                cls_arr = (
                    boxes.cls.cpu().numpy() if hasattr(boxes.cls, "cpu") else boxes.cls
                )
                conf_arr = (
                    boxes.conf.cpu().numpy()
                    if hasattr(boxes.conf, "cpu")
                    else boxes.conf
                )
                for i in range(len(xyxy)):
                    x1, y1, x2, y2 = [float(v) for v in xyxy[i]]
                    cls_idx = int(cls_arr[i])
                    cls_name = (
                        (model.names or {}).get(cls_idx, f"class_{cls_idx}")
                        if hasattr(model, "names")
                        else f"class_{cls_idx}"
                    )
                    dets.append(
                        {
                            "label": str(cls_name),
                            "confidence": float(conf_arr[i]),
                            "bbox": [x1 / w, y1 / h, x2 / w, y2 / h],
                        }
                    )

            count = _write_yolo_txt(path, dets, class_to_id)
            if dets:
                async with AsyncSessionLocal() as db:
                    db_row = await db.get(DatasetImage, row.id)
                    if db_row is not None:
                        db_row.annotations = {
                            "auto_labeled": True,
                            "model_path": model_path,
                            "labels": [
                                {
                                    "class": d["label"],
                                    "bbox": d["bbox"],
                                    "confidence": d["confidence"],
                                }
                                for d in dets
                            ],
                        }
                        db_row.width = w
                        db_row.height = h
                        await db.commit()
            done += 1
            if count:
                labeled += 1
            if done % 10 == 0 or done == total:
                await _set_progress(
                    redis_client,
                    job_id,
                    {
                        "job_id": job_id,
                        "status": "running",
                        "total": total,
                        "done": done,
                        "labeled": labeled,
                    },
                )
        except Exception:
            logger.exception("auto_label failed for image %s", row.id)
            done += 1

    await _set_progress(
        redis_client,
        job_id,
        {
            "job_id": job_id,
            "status": "completed",
            "total": total,
            "done": done,
            "labeled": labeled,
        },
    )


async def consume_auto_label(redis_client: aioredis.Redis) -> None:
    logger.info("Auto-label consumer listening on %s", AUTO_LABEL_QUEUE_KEY)
    while True:
        try:
            result = await redis_client.blpop(AUTO_LABEL_QUEUE_KEY, timeout=1)
            if result is None:
                continue
            _, raw = result
            payload = raw.decode() if isinstance(raw, bytes) else raw
            try:
                task = json.loads(payload)
            except json.JSONDecodeError:
                logger.error("Invalid JSON in auto_label_queue: %s", payload[:200])
                continue
            if task.get("action") != "auto_label":
                continue
            await _process_one_job(task, redis_client)
        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("Error in auto-label consumer")
            await asyncio.sleep(1)
