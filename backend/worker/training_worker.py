import asyncio
import json
import logging
import os
import signal
import sys
import threading
import traceback
from datetime import datetime, timezone
from uuid import UUID

import redis.asyncio as aioredis

from worker.config import get_worker_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("training-worker")

# API ใช้ engine เดียวกัน (echo ตาม DEBUG) — ใน worker ไม่ต้องพิมพ์ SQL ทุก commit ซ้ำใน log
for _sql_log in ("sqlalchemy.engine", "sqlalchemy.pool", "sqlalchemy.orm"):
    logging.getLogger(_sql_log).setLevel(logging.WARNING)

TRAINING_QUEUE_KEY = "ai_vision:training_queue"
PROGRESS_PREFIX = "ai_vision:training_progress:"


async def _update_job_progress(job_uuid: UUID, progress: int) -> None:
    from app.db.session import AsyncSessionLocal
    from app.models.ai_studio import TrainingJob
    from sqlalchemy import select

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(TrainingJob).where(TrainingJob.id == job_uuid))
        job = result.scalar_one_or_none()
        if job:
            job.progress = progress
            await db.commit()


async def run_training(task: dict, redis_client: aioredis.Redis) -> None:
    job_id = task["job_id"]
    try:
        job_uuid = UUID(str(job_id))
    except ValueError:
        logger.error("Invalid job_id (not a UUID): %s", job_id)
        return

    base_model = task.get("base_model", "yolov8n.pt")
    config = task.get("config") or {}
    epochs = int(config.get("epochs", 50))
    batch_size = int(config.get("batch_size", 16))
    imgsz = int(config.get("imgsz", 640))

    from worker.yolo_train_runner import (
        copy_weights_to_model_store,
        find_data_yaml,
        run_yolo_training_sync,
        sanitize_train_extras,
    )

    settings = get_worker_settings()
    train_extras = sanitize_train_extras(config)
    cfg_device = config.get("device")
    if isinstance(cfg_device, str) and cfg_device.strip():
        device: str | int = cfg_device.strip()
    elif isinstance(cfg_device, int) and not isinstance(cfg_device, bool):
        device = cfg_device
    else:
        wd = settings.WORKER_DEVICE or "cpu"
        device = wd

    logger.info(
        "Starting training job %s: base=%s, epochs=%d, DATASETS_DIR=%s, MODELS_DIR=%s, device=%s, train_extras=%s",
        job_id,
        base_model,
        epochs,
        settings.DATASETS_DIR,
        settings.MODELS_DIR,
        device,
        train_extras,
    )

    progress_key = f"{PROGRESS_PREFIX}{job_id}"
    from app.db.session import AsyncSessionLocal
    from app.models.ai_studio import TrainingJob
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(TrainingJob)
            .options(selectinload(TrainingJob.dataset))
            .where(TrainingJob.id == job_uuid)
        )
        job = result.scalar_one_or_none()
        if job is None:
            logger.error("TrainingJob not found: %s", job_id)
            return
        job.status = "running"
        job.started_at = datetime.now(timezone.utc)
        job.progress = 0
        await db.commit()
        storage = job.dataset.storage_path if job.dataset else None

    if not storage or not os.path.isdir(os.path.abspath(storage)):
        err = "Dataset storage_path missing or not a directory; upload a YOLO ZIP to this dataset first."
        await _fail_job(job_uuid, err, redis_client, progress_key)
        return

    yaml_path = find_data_yaml(storage)
    if not yaml_path:
        err = (
            "No data.yaml under dataset storage. Upload a YOLO-format ZIP "
            "(data.yaml + train/valid images & labels)."
        )
        await _fail_job(job_uuid, err, redis_client, progress_key)
        return

    models_dir = settings.MODELS_DIR
    run_name = job_uuid.hex

    training_done = threading.Event()
    progress_holder: dict[str, int] = {"epoch": 0}
    last_logged_epoch = -1

    async def _poll_progress() -> None:
        nonlocal last_logged_epoch
        try:
            while not training_done.is_set():
                ep = min(progress_holder["epoch"], epochs)
                progress = int(min(99, (ep / max(epochs, 1)) * 100))
                await redis_client.set(
                    progress_key,
                    json.dumps(
                        {
                            "job_id": job_id,
                            "epoch": ep,
                            "total_epochs": epochs,
                            "progress": progress,
                            "status": "running",
                        }
                    ),
                    ex=86400,
                )
                await _update_job_progress(job_uuid, progress)
                if ep != last_logged_epoch:
                    last_logged_epoch = ep
                    logger.info("Job %s: epoch %d/%d (%d%%)", job_id, ep, epochs, progress)
                await asyncio.sleep(2.0)
        except asyncio.CancelledError:
            raise

    def _train_sync() -> tuple[str, dict]:
        try:

            def _on_epoch(done_eps: int, total_eps: int) -> None:
                progress_holder["epoch"] = int(done_eps)

            return run_yolo_training_sync(
                data_yaml=yaml_path,
                base_model=base_model,
                epochs=epochs,
                batch=batch_size,
                imgsz=imgsz,
                models_dir=models_dir,
                run_name=run_name,
                device=device,
                yolo_cache_dir=settings.YOLO_CACHE_DIR,
                on_epoch=_on_epoch,
                train_extras=train_extras,
            )
        finally:
            training_done.set()

    poll_task = asyncio.create_task(_poll_progress())
    best_src: str | None = None
    metrics: dict = {}
    try:
        best_src, metrics = await asyncio.to_thread(_train_sync)
        progress_holder["epoch"] = epochs
    except Exception as e:
        logger.exception("Training job %s failed", job_id)
        tb = traceback.format_exc()
        msg = f"{type(e).__name__}: {e}\n{tb}"[:8000]
        await _fail_job(job_uuid, msg, redis_client, progress_key)
        return
    finally:
        training_done.set()
        poll_task.cancel()
        try:
            await poll_task
        except asyncio.CancelledError:
            pass

    result_path = os.path.join(models_dir, f"custom_{job_uuid.hex[:8]}.pt")
    try:
        copy_weights_to_model_store(best_src, result_path)
    except Exception:
        logger.exception("Copy weights failed; using trainer output path")
        result_path = best_src

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(TrainingJob).where(TrainingJob.id == job_uuid))
        job = result.scalar_one_or_none()
        if job:
            job.status = "completed"
            job.progress = 100
            job.result_model_path = result_path
            job.metrics = metrics if metrics else None
            job.completed_at = datetime.now(timezone.utc)
            job.error_message = None
            await db.commit()

    await redis_client.set(
        progress_key,
        json.dumps({"job_id": job_id, "progress": 100, "status": "completed"}),
        ex=86400,
    )
    logger.info("Training job %s completed → %s", job_id, result_path)


async def _fail_job(
    job_uuid: UUID,
    message: str,
    redis_client: aioredis.Redis,
    progress_key: str,
) -> None:
    from app.db.session import AsyncSessionLocal
    from app.models.ai_studio import TrainingJob
    from sqlalchemy import select

    logger.error("Job %s: %s", job_uuid, message[:500])
    try:
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(TrainingJob).where(TrainingJob.id == job_uuid))
            job = result.scalar_one_or_none()
            if job:
                job.status = "failed"
                job.error_message = message[:8000]
                job.completed_at = datetime.now(timezone.utc)
                await db.commit()
    except Exception:
        logger.exception("Failed to persist failed job status")

    try:
        await redis_client.set(
            progress_key,
            json.dumps(
                {
                    "job_id": str(job_uuid),
                    "progress": 0,
                    "status": "failed",
                    "error": message[:2000],
                }
            ),
            ex=86400,
        )
    except Exception:
        logger.exception("Failed to set Redis progress for failed job")


async def process_tasks(redis_client: aioredis.Redis) -> None:
    logger.info("Training Worker listening on queue: %s", TRAINING_QUEUE_KEY)

    while True:
        try:
            result = await redis_client.blpop(TRAINING_QUEUE_KEY, timeout=1)
            if result is None:
                continue

            _, raw = result
            payload = raw.decode() if isinstance(raw, bytes) else raw

            try:
                task = json.loads(payload)
            except json.JSONDecodeError:
                logger.error("Invalid JSON: %s", payload[:200])
                continue

            action = task.get("action")
            if action == "train":
                await run_training(task, redis_client)
            else:
                logger.warning("Unknown action: %s", action)

        except asyncio.CancelledError:
            break
        except Exception:
            logger.exception("Error processing training task")
            await asyncio.sleep(1)


async def main() -> None:
    settings = get_worker_settings()
    redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=False)

    try:
        await redis_client.ping()
        logger.info("Connected to Redis at %s", settings.REDIS_URL)
    except Exception:
        logger.exception("Failed to connect to Redis")
        sys.exit(1)

    loop = asyncio.get_event_loop()
    shutdown_event = asyncio.Event()

    def _signal_handler():
        shutdown_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _signal_handler)
        except NotImplementedError:
            pass

    task = asyncio.create_task(process_tasks(redis_client))
    await shutdown_event.wait()

    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    await redis_client.aclose()
    logger.info("Training Worker shutdown complete")


if __name__ == "__main__":
    asyncio.run(main())
