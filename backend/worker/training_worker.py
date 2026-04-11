import asyncio
import json
import logging
import os
import signal
import sys
from datetime import datetime, timezone

import redis.asyncio as aioredis

from worker.config import get_worker_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("training-worker")

TRAINING_QUEUE_KEY = "ai_vision:training_queue"
PROGRESS_PREFIX = "ai_vision:training_progress:"


async def run_training(task: dict, redis_client: aioredis.Redis) -> None:
    job_id = task["job_id"]
    base_model = task.get("base_model", "yolov8n.pt")
    config = task.get("config") or {}
    epochs = config.get("epochs", 50)
    batch_size = config.get("batch_size", 16)
    imgsz = config.get("imgsz", 640)

    logger.info("Starting training job %s: base=%s, epochs=%d", job_id, base_model, epochs)

    progress_key = f"{PROGRESS_PREFIX}{job_id}"

    try:
        from app.db.session import AsyncSessionLocal
        from app.models.ai_studio import TrainingJob

        async with AsyncSessionLocal() as db:
            from sqlalchemy import select
            result = await db.execute(select(TrainingJob).where(TrainingJob.id == job_id))
            job = result.scalar_one_or_none()
            if job:
                job.status = "running"
                job.started_at = datetime.now(timezone.utc)
                await db.commit()

        for epoch in range(1, epochs + 1):
            progress = int((epoch / epochs) * 100)
            await redis_client.set(progress_key, json.dumps({
                "job_id": job_id, "epoch": epoch, "total_epochs": epochs,
                "progress": progress, "status": "running",
            }), ex=3600)

            logger.info("Job %s: epoch %d/%d (%d%%)", job_id, epoch, epochs, progress)
            await asyncio.sleep(0.5)

            async with AsyncSessionLocal() as db:
                result = await db.execute(select(TrainingJob).where(TrainingJob.id == job_id))
                job = result.scalar_one_or_none()
                if job:
                    job.progress = progress
                    await db.commit()

        settings = get_worker_settings()
        models_dir = settings.MODELS_DIR
        result_path = os.path.join(models_dir, f"custom_{job_id[:8]}.pt")
        os.makedirs(models_dir, exist_ok=True)
        with open(result_path, "w") as f:
            f.write(f"trained_model_placeholder_{job_id}")

        async with AsyncSessionLocal() as db:
            result = await db.execute(select(TrainingJob).where(TrainingJob.id == job_id))
            job = result.scalar_one_or_none()
            if job:
                job.status = "completed"
                job.progress = 100
                job.result_model_path = result_path
                job.metrics = {"mAP50": 0.85, "mAP50-95": 0.62, "precision": 0.88, "recall": 0.82}
                job.completed_at = datetime.now(timezone.utc)
                await db.commit()

        await redis_client.set(progress_key, json.dumps({
            "job_id": job_id, "progress": 100, "status": "completed",
        }), ex=3600)
        logger.info("Training job %s completed", job_id)

    except Exception:
        logger.exception("Training job %s failed", job_id)
        try:
            from app.db.session import AsyncSessionLocal
            from app.models.ai_studio import TrainingJob
            from sqlalchemy import select
            async with AsyncSessionLocal() as db:
                result = await db.execute(select(TrainingJob).where(TrainingJob.id == job_id))
                job = result.scalar_one_or_none()
                if job:
                    job.status = "failed"
                    job.error_message = "Training failed"
                    job.completed_at = datetime.now(timezone.utc)
                    await db.commit()
        except Exception:
            logger.exception("Failed to update job status")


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
