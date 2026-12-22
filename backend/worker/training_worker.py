import asyncio
import json
import logging
import os
import signal
import sys
import threading
import traceback
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import redis.asyncio as aioredis

from worker import metrics as worker_metrics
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
# Phase 2.2 — Pub/Sub channel for live training log + progress events
TRAINING_LOG_CHANNEL = "ai_vision:training_log"


def training_job_storage_path(job: object) -> str | None:
    """Prefer the pinned dataset version path, then the working dataset root."""
    version = getattr(job, "dataset_version", None)
    version_path = (
        getattr(version, "storage_path", None) if version is not None else None
    )
    if version_path:
        return str(version_path)
    dataset = getattr(job, "dataset", None)
    dataset_path = (
        getattr(dataset, "storage_path", None) if dataset is not None else None
    )
    return str(dataset_path) if dataset_path else None


async def _publish_training_event(
    redis_client: aioredis.Redis,
    job_uuid: UUID,
    *,
    kind: str,
    message: str | None = None,
    progress: int | None = None,
    epoch: int | None = None,
    total_epochs: int | None = None,
    extra: dict | None = None,
) -> None:
    """Publish a per-line training event so the UI Detail page can tail it via WS."""
    payload: dict = {
        "job_id": str(job_uuid),
        "kind": kind,
        "ts": datetime.now(UTC).isoformat(),
    }
    if message is not None:
        payload["message"] = message[:2000]
    if progress is not None:
        payload["progress"] = int(progress)
    if epoch is not None:
        payload["epoch"] = int(epoch)
    if total_epochs is not None:
        payload["total_epochs"] = int(total_epochs)
    if extra:
        payload.update(extra)
    try:
        await redis_client.publish(TRAINING_LOG_CHANNEL, json.dumps(payload))
    except Exception:
        logger.exception("Failed to publish training event for %s", job_uuid)


async def _update_job_progress(job_uuid: UUID, progress: int) -> None:
    from sqlalchemy import select

    from app.db.session import AsyncSessionLocal
    from app.models.ai_studio import TrainingJob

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
    config = dict(task.get("config") or {})
    resume = bool(task.get("resume"))
    config.pop("resume", None)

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

    from worker.torch_device import effective_yolo_device

    if isinstance(device, str) and device.strip().lower().startswith("cuda"):
        requested = device.strip()
        resolved = effective_yolo_device(requested)
        if resolved != requested:
            logger.warning(
                "Training device adjusted: %s -> %s (PyTorch wheel lacks GPU SM arch; "
                "rebuild worker image with cu128 or set device=cpu in job config)",
                requested,
                resolved,
            )
        device = resolved
    elif isinstance(device, int) and not isinstance(device, bool) and device >= 0:
        resolved = effective_yolo_device(f"cuda:{device}")
        if resolved == "cpu":
            logger.warning(
                "Training device adjusted: cuda:%s -> cpu (PyTorch wheel lacks GPU SM arch)",
                device,
            )
            device = "cpu"

    logger.info(
        "Starting training job %s: resume=%s base=%s epochs=%d DATASETS_DIR=%s MODELS_DIR=%s device=%s train_extras=%s",
        job_id,
        resume,
        base_model,
        epochs,
        settings.DATASETS_DIR,
        settings.MODELS_DIR,
        device,
        train_extras,
    )

    progress_key = f"{PROGRESS_PREFIX}{job_id}"
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload

    from app.db.session import AsyncSessionLocal
    from app.models.ai_studio import TrainingJob

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(TrainingJob)
            .options(
                selectinload(TrainingJob.dataset),
                selectinload(TrainingJob.dataset_version),
            )
            .where(TrainingJob.id == job_uuid)
        )
        job = result.scalar_one_or_none()
        if job is None:
            logger.error("TrainingJob not found: %s", job_id)
            return
        job.status = "running"
        job.started_at = datetime.now(UTC)
        if not resume:
            job.progress = 0
        job.error_message = None
        job.completed_at = None
        # Phase 4.2 — stamp reproducibility metadata into TrainingJob.config so
        # the run can later be rebuilt with the same versions / seed / extras.
        from worker.yolo_train_runner import collect_runtime_versions

        cfg_now: dict = dict(job.config) if isinstance(job.config, dict) else {}
        cfg_now.setdefault(
            "seed", train_extras.get("seed") or int.from_bytes(os.urandom(2), "big")
        )
        cfg_now["reproducibility"] = collect_runtime_versions() | {
            "resolved_train_extras": dict(train_extras),
        }
        job.config = cfg_now
        train_extras.setdefault("seed", cfg_now["seed"])
        await db.commit()
        storage = training_job_storage_path(job)

    if not storage or not os.path.isdir(os.path.abspath(storage)):
        err = (
            "Dataset version storage is missing; snapshot the dataset before training."
        )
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

    from ivap_vision.ai_core_train import (
        CoreTrainError,
        ai_core_train_enabled,
        run_core_training_sync,
    )

    if ai_core_train_enabled():
        dest = os.path.join(models_dir, f"custom_{job_uuid.hex[:8]}.pt")
        try:
            from app.services.ai_core_registry import ai_core_model_key

            model_key = ai_core_model_key(
                task.get("company_id") or "",
                Path(str(base_model)).stem if base_model else "yolo",
            )
            await _publish_training_event(
                redis_client,
                job_uuid,
                kind="started",
                message=f"Handing training to ai-core registry modelKey={model_key}",
                progress=1,
                epoch=0,
                total_epochs=epochs,
            )
            best_src, metrics = await asyncio.to_thread(
                run_core_training_sync,
                storage=storage,
                model_key=model_key,
                epochs=epochs,
                imgsz=imgsz,
                dest_weights=dest,
            )
        except Exception as e:
            msg = f"{type(e).__name__}: {e}"
            if isinstance(e, CoreTrainError):
                msg = str(e)
            await _fail_job(job_uuid, msg, redis_client, progress_key)
            return
        result_path = dest if os.path.isfile(dest) else best_src
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(TrainingJob).where(TrainingJob.id == job_uuid)
            )
            job = result.scalar_one_or_none()
            if job:
                job.status = "completed"
                job.progress = 100
                job.result_model_path = result_path
                job.metrics = metrics if metrics else None
                job.completed_at = datetime.now(UTC)
                job.error_message = None
                await db.commit()
        await redis_client.set(
            progress_key,
            json.dumps({"job_id": job_id, "progress": 100, "status": "completed"}),
            ex=86400,
        )
        await _publish_training_event(
            redis_client,
            job_uuid,
            kind="completed",
            message="Training completed via ai-core",
            progress=100,
            epoch=epochs,
            total_epochs=epochs,
            extra={"result_model_path": result_path, "metrics": metrics or {}},
        )
        logger.info("Training job %s completed via ai-core → %s", job_id, result_path)
        return

    from worker.yolo_train_runner import read_completed_epochs_from_run

    seed_epoch = read_completed_epochs_from_run(models_dir, run_name) if resume else 0
    if resume and seed_epoch > 0:
        seed_progress = int(min(99, (seed_epoch / max(epochs, 1)) * 100))
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(TrainingJob).where(TrainingJob.id == job_uuid)
            )
            job_row = result.scalar_one_or_none()
            if job_row:
                job_row.progress = seed_progress
                await db.commit()
        logger.info(
            "Job %s: resume from epoch %d/%d (%d%%) per results.csv",
            job_id,
            seed_epoch,
            epochs,
            seed_progress,
        )

    training_done = threading.Event()
    progress_holder: dict[str, int] = {"epoch": seed_epoch}
    last_logged_epoch = seed_epoch if seed_epoch > 0 else -1

    async def _push_progress_snapshot(ep: int) -> None:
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

    epoch_floor = seed_epoch if resume else 0

    async def _poll_progress() -> None:
        nonlocal last_logged_epoch
        try:
            while not training_done.is_set():
                ep = min(max(progress_holder["epoch"], epoch_floor), epochs)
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
                    logger.info(
                        "Job %s: epoch %d/%d (%d%%)", job_id, ep, epochs, progress
                    )
                    await _publish_training_event(
                        redis_client,
                        job_uuid,
                        kind="epoch",
                        message=f"epoch {ep}/{epochs} ({progress}%)",
                        progress=progress,
                        epoch=ep,
                        total_epochs=epochs,
                    )
                await asyncio.sleep(2.0)
        except asyncio.CancelledError:
            raise

    def _train_sync() -> tuple[str, dict]:
        try:

            def _on_epoch(done_eps: int, total_eps: int) -> None:
                # Ultralytics on_train_start can report epoch 0 before checkpoint state loads.
                progress_holder["epoch"] = max(progress_holder["epoch"], int(done_eps))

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
                resume=resume,
            )
        finally:
            training_done.set()

    poll_task = asyncio.create_task(_poll_progress())
    best_src: str | None = None
    metrics: dict = {}
    worker_metrics.training_jobs_active.inc()
    from worker.training_cuda_guard import (
        TrainingCudaUnavailableError,
        cuda_training_failure_hint,
        is_cuda_training_failure,
        prepare_cuda_for_training,
    )

    try:
        prepare_cuda_for_training(device)
    except TrainingCudaUnavailableError as e:
        worker_metrics.training_jobs_total.labels(status="failed").inc()
        await _fail_job(job_uuid, str(e), redis_client, progress_key)
        return

    start_progress = int(min(99, (seed_epoch / max(epochs, 1)) * 100))
    if resume and seed_epoch > 0:
        await _push_progress_snapshot(seed_epoch)

    await _publish_training_event(
        redis_client,
        job_uuid,
        kind="started",
        message=(
            f"Training resumed from epoch {seed_epoch}/{epochs} — device={device}"
            if resume and seed_epoch > 0
            else (
                f"Training resumed from checkpoint — epochs={epochs}, device={device}"
                if resume
                else f"Training started — base={base_model}, epochs={epochs}, batch={batch_size}, imgsz={imgsz}, device={device}"
            )
        ),
        progress=start_progress,
        epoch=seed_epoch,
        total_epochs=epochs,
    )
    try:
        best_src, metrics = await asyncio.to_thread(_train_sync)
        progress_holder["epoch"] = epochs
    except Exception as e:
        logger.exception("Training job %s failed", job_id)
        tb = traceback.format_exc()
        prefix = ""
        if is_cuda_training_failure(e):
            prefix = cuda_training_failure_hint() + "\n\n"
        msg = f"{prefix}{type(e).__name__}: {e}\n{tb}"[:8000]
        worker_metrics.training_jobs_total.labels(status="failed").inc()
        await _fail_job(job_uuid, msg, redis_client, progress_key)
        return
    finally:
        training_done.set()
        poll_task.cancel()
        try:
            await poll_task
        except asyncio.CancelledError:
            pass
        worker_metrics.training_jobs_active.dec()

    result_path = os.path.join(models_dir, f"custom_{job_uuid.hex[:8]}.pt")
    try:
        copy_weights_to_model_store(best_src, result_path)
    except Exception:
        logger.exception("Copy weights failed; using trainer output path")
        result_path = best_src

    # Phase 1.5 — persist Ultralytics run artifacts (results.csv, PR_curve.png,
    # confusion_matrix.png) into MODEL_ARTIFACTS_DIR/<job_id>/ so the API can
    # serve them via /training-runs/<job_id>/ StaticFiles mount.
    # Non-fatal: weights are already saved; a permission error here must not
    # leave the job stuck at progress=99 in the database.
    artifacts_root = os.environ.get("MODEL_ARTIFACTS_DIR", "/app/model_artifacts")
    job_artifact_dir = os.path.join(artifacts_root, str(job_uuid))
    try:
        os.makedirs(job_artifact_dir, exist_ok=True)
        run_dir = os.path.dirname(os.path.dirname(best_src)) if best_src else None
        if run_dir and os.path.isdir(run_dir):
            import shutil

            for fname in (
                "results.csv",
                "args.yaml",
                "results.png",
                "confusion_matrix.png",
                "confusion_matrix_normalized.png",
                "PR_curve.png",
                "P_curve.png",
                "R_curve.png",
                "F1_curve.png",
                "labels.jpg",
                "train_batch0.jpg",
                "val_batch0_pred.jpg",
            ):
                src = os.path.join(run_dir, fname)
                if os.path.isfile(src):
                    try:
                        shutil.copy2(src, os.path.join(job_artifact_dir, fname))
                    except Exception:
                        logger.exception("Failed to copy artifact %s", src)
    except Exception:
        logger.exception(
            "Failed to persist training run artifacts for %s (job will still complete)",
            job_uuid,
        )

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(TrainingJob).where(TrainingJob.id == job_uuid))
        job = result.scalar_one_or_none()
        if job:
            job.status = "completed"
            job.progress = 100
            job.result_model_path = result_path
            job.metrics = metrics if metrics else None
            job.completed_at = datetime.now(UTC)
            job.error_message = None
            await db.commit()

    await redis_client.set(
        progress_key,
        json.dumps({"job_id": job_id, "progress": 100, "status": "completed"}),
        ex=86400,
    )
    await _publish_training_event(
        redis_client,
        job_uuid,
        kind="completed",
        message="Training completed",
        progress=100,
        epoch=epochs,
        total_epochs=epochs,
        extra={"result_model_path": result_path, "metrics": metrics or {}},
    )

    # Emit final-metric gauges for Prometheus dashboards
    worker_metrics.training_jobs_total.labels(status="completed").inc()
    for metric_name in (
        "metrics/mAP50(B)",
        "metrics/mAP50-95(B)",
        "metrics/precision(B)",
        "metrics/recall(B)",
        "mAP50",
        "mAP50-95",
        "precision",
        "recall",
    ):
        val = (metrics or {}).get(metric_name)
        if isinstance(val, (int, float)):
            try:
                worker_metrics.training_final_metric.labels(
                    job_id=str(job_uuid),
                    metric=metric_name.replace("metrics/", "").replace("(B)", ""),
                ).set(float(val))
            except Exception:
                pass

    logger.info("Training job %s completed → %s", job_id, result_path)


async def _fail_job(
    job_uuid: UUID,
    message: str,
    redis_client: aioredis.Redis,
    progress_key: str,
) -> None:
    from sqlalchemy import select

    from app.db.session import AsyncSessionLocal
    from app.models.ai_studio import TrainingJob

    logger.error("Job %s: %s", job_uuid, message[:500])
    try:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(TrainingJob).where(TrainingJob.id == job_uuid)
            )
            job = result.scalar_one_or_none()
            if job:
                job.status = "failed"
                job.error_message = message[:8000]
                job.completed_at = datetime.now(UTC)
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

    await _publish_training_event(
        redis_client,
        job_uuid,
        kind="failed",
        message=message[:2000],
        progress=0,
    )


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

            from ivap_vision.jobs import job_version_supported

            if not job_version_supported(task):
                logger.error(
                    "Unsupported training job version=%s payload=%s",
                    task.get("version"),
                    payload[:200],
                )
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

    if settings.ENABLE_METRICS_EXPORTER:
        worker_metrics.start_metrics_server(settings.METRICS_PORT_TRAINING)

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
