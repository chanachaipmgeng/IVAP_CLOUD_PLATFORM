import asyncio
import json
import logging
import os
import shutil
import time
import uuid as uuid_mod
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

import redis.asyncio as aioredis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants.playground_queue import (
    PLAYGROUND_PENDING_SUBDIR,
    PLAYGROUND_QUEUE_KEY,
    playground_result_key,
)
from app.core.config import get_settings
from app.core.exceptions import (
    BadRequestException,
    GatewayTimeoutException,
    NotFoundException,
)
from app.models.ai_studio import TrainingJob
from app.models.vision import AIModel
from app.schemas.ai_studio_schema import TrainingJobCreate, TrainingJobResponse

if TYPE_CHECKING:
    from app.models.algorithm import AlgorithmDefinition

logger = logging.getLogger(__name__)

PLAYGROUND_DIR = os.environ.get("PLAYGROUND_DIR", "/app/playground")
TRAINING_QUEUE_KEY = "ai_vision:training_queue"


def training_job_last_checkpoint_path(job_id: UUID) -> str:
    """Ultralytics writes ``last.pt`` here (same ``run_name`` as ``job_id.hex``)."""
    settings = get_settings()
    root = os.path.abspath(settings.MODELS_DIR)
    return os.path.join(root, "_train_runs", job_id.hex, "weights", "last.pt")


def training_job_run_dir(job_id: UUID) -> str:
    settings = get_settings()
    root = os.path.abspath(settings.MODELS_DIR)
    return os.path.join(root, "_train_runs", job_id.hex)


_RESUMABLE_TRAINING_STATUSES = frozenset({"failed", "cancelled", "running"})
_DELETABLE_TRAINING_STATUSES = frozenset({"completed", "failed"})


def _training_progress_from_run_csv(job: TrainingJob) -> int | None:
    """Best-effort progress from Ultralytics results.csv (running jobs on shared MODELS_DIR)."""
    if job.status != "running":
        return None
    settings = get_settings()
    try:
        from worker.yolo_train_runner import read_completed_epochs_from_run

        cfg = job.config if isinstance(job.config, dict) else {}
        epochs = int(cfg.get("epochs") or 50)
        if epochs < 1:
            return None
        done = read_completed_epochs_from_run(settings.MODELS_DIR, job.id.hex)
        if done <= 0:
            return None
        return int(min(99, (done / epochs) * 100))
    except Exception:
        return None


def effective_training_job_progress(job: TrainingJob) -> int:
    """DB progress, elevated by on-disk epoch log when the worker snapshot is stale."""
    base = int(job.progress or 0)
    csv_pct = _training_progress_from_run_csv(job)
    if csv_pct is None:
        return base
    return max(base, csv_pct)


def training_job_resume_available(job: TrainingJob) -> bool:
    """Expose on API — jobs with ``last.pt`` can resume (incl. stuck ``running``)."""
    if job.status in ("completed", "queued"):
        return False
    if job.status not in _RESUMABLE_TRAINING_STATUSES:
        return False
    return os.path.isfile(training_job_last_checkpoint_path(job.id))


def _class_list_from_job(job: TrainingJob) -> list[str] | None:
    """Class names frozen for a training job: version yaml, config, then metrics."""
    version = getattr(job, "dataset_version", None)
    storage = getattr(version, "storage_path", None) if version is not None else None
    if storage and os.path.isdir(storage):
        from app.services.dataset_service import read_dataset_class_names

        names = read_dataset_class_names(storage)
        if names:
            return names
    cfg = job.config if isinstance(job.config, dict) else {}
    classes = cfg.get("classes")
    if isinstance(classes, list):
        cleaned = [str(c).strip() for c in classes if str(c).strip()]
        if cleaned:
            return cleaned
    metrics = job.metrics if isinstance(job.metrics, dict) else {}
    metric_names = metrics.get("__class_names__")
    if isinstance(metric_names, list):
        cleaned = [str(c).strip() for c in metric_names if str(c).strip()]
        if cleaned:
            return cleaned
    return None


def build_training_job_response(
    job: TrainingJob,
    *,
    dataset_name: str | None = None,
    dataset_version_label: str | None = None,
) -> TrainingJobResponse:
    resolved_name = dataset_name or job.dataset_name_snapshot
    if resolved_name is None and getattr(job, "dataset", None) is not None:
        resolved_name = job.dataset.name
    resolved_version = dataset_version_label or job.dataset_version_label_snapshot
    if resolved_version is None and getattr(job, "dataset_version", None) is not None:
        resolved_version = job.dataset_version.version_label
    dataset_removed = job.dataset_id is None and bool(resolved_name)
    return TrainingJobResponse(
        id=job.id,
        company_id=job.company_id,
        dataset_id=job.dataset_id,
        dataset_name=resolved_name,
        dataset_removed=dataset_removed,
        dataset_version_id=job.dataset_version_id,
        dataset_version_label=resolved_version,
        class_list=_class_list_from_job(job),
        base_model=job.base_model,
        config=job.config,
        status=job.status,
        progress=effective_training_job_progress(job),
        result_model_path=job.result_model_path,
        metrics=job.metrics,
        started_at=job.started_at,
        completed_at=job.completed_at,
        error_message=job.error_message,
        created_at=job.created_at,
        resume_available=training_job_resume_available(job),
    )


_VIDEO_SUFFIX_BY_EXT = {
    ".mp4",
    ".webm",
    ".mov",
    ".mkv",
    ".avi",
    ".m4v",
}
_VIDEO_SUFFIX_BY_MIME = {
    "video/mp4": ".mp4",
    "video/webm": ".webm",
    "video/quicktime": ".mov",
    "video/x-msvideo": ".avi",
    "video/x-matroska": ".mkv",
    "video/x-m4v": ".m4v",
}


def _video_temp_suffix(filename: str | None, content_type: str | None) -> str:
    if filename:
        ext = os.path.splitext(filename)[1].lower()
        if ext in _VIDEO_SUFFIX_BY_EXT:
            return ext
    if content_type:
        mime = content_type.split(";", 1)[0].strip().lower()
        if mime in _VIDEO_SUFFIX_BY_MIME:
            return _VIDEO_SUFFIX_BY_MIME[mime]
    return ".mp4"


def extract_first_frame_jpeg_from_video(
    video_bytes: bytes,
    *,
    filename: str | None = None,
    content_type: str | None = None,
) -> bytes:
    """Decode first readable frame from video bytes; return JPEG bytes (API-only, lightweight OpenCV)."""
    import tempfile

    import cv2

    if len(video_bytes) > 80 * 1024 * 1024:
        raise BadRequestException(detail="Video file too large (max 80MB)")
    suffix = _video_temp_suffix(filename, content_type)
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(video_bytes)
        path = tmp.name
    try:
        cap = cv2.VideoCapture(path)
        ret, frame = cap.read()
        cap.release()
        if not ret or frame is None:
            raise BadRequestException(detail="Could not read a frame from the video")
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if not ok:
            raise BadRequestException(detail="Could not encode video frame")
        return buf.tobytes()
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


async def _wait_playground_worker_result(
    redis: aioredis.Redis,
    job_id: str,
    pending_full_path: str,
    timeout_sec: float,
) -> dict:
    """Poll Redis for worker JSON result; delete pending file on timeout."""
    rkey = playground_result_key(job_id)
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        raw = await redis.get(rkey)
        if raw:
            text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
            data = json.loads(text)
            try:
                await redis.delete(rkey)
            except Exception:
                pass
            err = data.pop("error", None)
            if err:
                raise BadRequestException(detail=str(err))
            return data
        await asyncio.sleep(0.05)

    try:
        os.unlink(pending_full_path)
    except OSError:
        pass
    raise GatewayTimeoutException(
        detail=(
            "Playground inference timed out. Ensure the AI worker is running, "
            "can reach Redis, and has the same `playground` volume mounted as the API."
        ),
    )


async def run_playground_inference_via_worker(
    redis: aioredis.Redis,
    image_bytes: bytes,
    algorithm_code: str,
    confidence: float,
    model_path: str | None = None,
    *,
    db: AsyncSession | None = None,
    company_id: UUID | None = None,
    source_kind: str = "image",
    file_size_bytes: int | None = None,
    original_filename: str | None = None,
    video_meta: dict | None = None,
) -> dict:
    """
    Enqueue image to the inference worker; block until PlaygroundResult dict is ready.
    ML (YOLO / InsightFace) does not run in the API process.
    """
    settings = get_settings()
    timeout_sec = max(5.0, float(settings.PLAYGROUND_JOB_TIMEOUT_SEC))

    job_id = uuid_mod.uuid4().hex
    pending_rel = f"{PLAYGROUND_PENDING_SUBDIR}/{job_id}.bin"
    full_path = os.path.join(PLAYGROUND_DIR, pending_rel)
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, "wb") as f:
        f.write(image_bytes)

    payload = json.dumps(
        {
            "job_id": job_id,
            "algorithm_code": algorithm_code,
            "confidence": confidence,
            "model_path": model_path,
            "pending_rel": pending_rel,
            "company_id": str(company_id) if company_id else None,
        }
    )
    enqueued_at = time.monotonic()
    await redis.rpush(PLAYGROUND_QUEUE_KEY, payload.encode("utf-8"))
    raw = await _wait_playground_worker_result(redis, job_id, full_path, timeout_sec)
    queue_wait_ms = (time.monotonic() - enqueued_at) * 1000 - float(
        raw.get("processing_time_ms") or 0
    )
    queue_wait_ms = max(0.0, queue_wait_ms)
    raw["queue_wait_ms"] = round(queue_wait_ms, 1)
    raw["job_id"] = job_id
    if video_meta:
        raw.setdefault("input_meta", {})
        if isinstance(raw["input_meta"], dict):
            raw["input_meta"].update(
                {
                    k: v
                    for k, v in video_meta.items()
                    if k in ("frame_count", "duration_sec", "frames_used")
                }
            )
    if company_id is not None and db is not None:
        from app.services import playground_service

        return await playground_service.finalize_playground_result(
            db,
            redis,
            company_id,
            raw,
            job_id=job_id,
            algorithm_code=algorithm_code,
            model_path=model_path,
            source_kind=source_kind,
            queue_wait_ms=queue_wait_ms,
            file_size_bytes=file_size_bytes,
            original_filename=original_filename,
            video_meta=video_meta,
        )
    return raw


async def run_playground_inference_from_video(
    redis: aioredis.Redis,
    video_bytes: bytes,
    algorithm_code: str,
    confidence: float,
    model_path: str | None = None,
    *,
    db: AsyncSession | None = None,
    company_id: UUID | None = None,
    original_filename: str | None = None,
    content_type: str | None = None,
) -> dict:
    from app.services import playground_service

    video_meta = playground_service.probe_video_metadata(
        video_bytes,
        filename=original_filename,
        content_type=content_type,
    )
    image_bytes = extract_first_frame_jpeg_from_video(
        video_bytes,
        filename=original_filename,
        content_type=content_type,
    )
    return await run_playground_inference_via_worker(
        redis,
        image_bytes,
        algorithm_code,
        confidence,
        model_path=model_path,
        db=db,
        company_id=company_id,
        source_kind="video_first_frame",
        file_size_bytes=len(video_bytes),
        original_filename=original_filename,
        video_meta=video_meta,
    )


async def create_training_job(
    db: AsyncSession,
    data: TrainingJobCreate,
    company_id: UUID,
    *,
    created_by: UUID | None = None,
) -> TrainingJob:
    from app.services import dataset_service

    dataset = await dataset_service.get_dataset(db, data.dataset_id, company_id)
    cfg = dict(data.config) if isinstance(data.config, dict) else {}
    requested_classes = cfg.get("classes")
    if isinstance(requested_classes, list) and requested_classes:
        names = [str(c).strip() for c in requested_classes if str(c).strip()]
        if names and dataset.storage_path:
            dataset_service.write_dataset_class_names(dataset.storage_path, names)
    elif dataset.storage_path:
        dataset_service.ensure_yolo_layout(dataset.storage_path)

    version = await dataset_service.resolve_training_dataset_version(
        db,
        dataset,
        company_id,
        data.dataset_version_id,
        created_by=created_by,
    )
    class_names = dataset_service.read_dataset_class_names(version.storage_path)
    if class_names:
        cfg["classes"] = class_names

    job = TrainingJob(
        company_id=company_id,
        dataset_id=data.dataset_id,
        dataset_name_snapshot=dataset.name,
        dataset_version_id=version.id,
        dataset_version_label_snapshot=version.version_label,
        base_model=data.base_model,
        config=cfg or data.config,
        status="queued",
    )
    db.add(job)
    await db.flush()
    return await get_training_job(db, job.id, company_id)


def _training_job_query(company_id: UUID | None):
    from sqlalchemy.orm import selectinload

    stmt = select(TrainingJob).options(
        selectinload(TrainingJob.dataset),
        selectinload(TrainingJob.dataset_version),
    )
    if company_id is not None:
        stmt = stmt.where(TrainingJob.company_id == company_id)
    return stmt


async def list_training_jobs(
    db: AsyncSession, company_id: UUID | None
) -> list[TrainingJob]:
    stmt = _training_job_query(company_id).order_by(TrainingJob.created_at.desc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def training_job_responses(
    db: AsyncSession, jobs: list[TrainingJob]
) -> list[TrainingJobResponse]:
    """Build API rows with dataset name/version resolved even when ORM relations are not loaded."""
    if not jobs:
        return []

    from app.models.ai_studio import Dataset, DatasetVersion

    dataset_ids = list({j.dataset_id for j in jobs if j.dataset_id})
    version_ids = list({j.dataset_version_id for j in jobs if j.dataset_version_id})

    name_by_id: dict[UUID, str] = {}
    if dataset_ids:
        rows = await db.execute(
            select(Dataset.id, Dataset.name).where(Dataset.id.in_(dataset_ids))  # noqa: company-id
        )
        name_by_id = {row[0]: row[1] for row in rows.all()}

    label_by_id: dict[UUID, str] = {}
    if version_ids:
        rows = await db.execute(
            select(DatasetVersion.id, DatasetVersion.version_label).where(
                DatasetVersion.id.in_(version_ids)
            )
        )
        label_by_id = {row[0]: row[1] for row in rows.all()}

    return [
        build_training_job_response(
            job,
            dataset_name=(
                name_by_id.get(job.dataset_id)
                if job.dataset_id
                else job.dataset_name_snapshot
            ),
            dataset_version_label=(
                label_by_id.get(job.dataset_version_id)
                if job.dataset_version_id
                else job.dataset_version_label_snapshot
            ),
        )
        for job in jobs
    ]


async def get_training_job(
    db: AsyncSession, job_id: UUID, company_id: UUID | None
) -> TrainingJob:
    stmt = _training_job_query(company_id).where(TrainingJob.id == job_id)
    result = await db.execute(stmt)
    job = result.scalar_one_or_none()
    if job is None:
        raise NotFoundException(detail="Training job not found")
    return job


async def enqueue_training_job(
    job: TrainingJob, redis_client, *, resume: bool = False
) -> None:
    payload = json.dumps(
        {
            "action": "train",
            "job_id": str(job.id),
            "company_id": str(job.company_id),
            "dataset_id": str(job.dataset_id),
            "base_model": job.base_model,
            "config": job.config,
            "resume": resume,
        }
    )
    await redis_client.rpush(TRAINING_QUEUE_KEY, payload)


async def resume_training_job(
    db: AsyncSession, job_id: UUID, company_id: UUID | None
) -> TrainingJob:
    """Re-queue a failed job using Ultralytics ``train(resume=True)`` when ``last.pt`` exists."""
    job = await get_training_job(db, job_id, company_id)
    if job.status == "completed":
        raise BadRequestException(detail="Job already completed")
    if job.status == "queued":
        raise BadRequestException(
            detail="Job has not started training yet; nothing to resume"
        )
    if job.status not in _RESUMABLE_TRAINING_STATUSES:
        raise BadRequestException(
            detail=f"Cannot resume job with status '{job.status}'.",
        )
    last_pt = training_job_last_checkpoint_path(job.id)
    if not os.path.isfile(last_pt):
        raise BadRequestException(
            detail="No checkpoint found (last.pt). Start a new training job instead.",
        )
    job.status = "queued"
    job.error_message = None
    job.completed_at = None
    await db.commit()
    await db.refresh(job)
    return job


async def cancel_training_job(
    db: AsyncSession, job_id: UUID, company_id: UUID | None
) -> TrainingJob:
    job = await get_training_job(db, job_id, company_id)
    if job.status not in ("queued", "running"):
        raise BadRequestException(detail="Job cannot be cancelled in current state")
    job.status = "failed"
    job.error_message = "Cancelled by user"
    job.completed_at = datetime.now(UTC)
    await db.flush()
    await db.refresh(job)
    return job


def _safe_rmtree(path: str) -> None:
    if os.path.isdir(path):
        shutil.rmtree(path, ignore_errors=True)
    elif os.path.isfile(path):
        try:
            os.remove(path)
        except OSError:
            pass


async def delete_training_job(
    db: AsyncSession,
    job_id: UUID,
    company_id: UUID | None,
    *,
    delete_artifacts: bool = True,
    delete_weights: bool = False,
) -> None:
    """Remove a finished training job row and optionally on-disk artifacts."""
    job = await get_training_job(db, job_id, company_id)
    if job.status not in _DELETABLE_TRAINING_STATUSES:
        raise BadRequestException(
            detail="Only completed or failed training jobs can be deleted. Cancel queued/running jobs first.",
        )

    if delete_weights and job.result_model_path:
        weights_path = os.path.abspath(job.result_model_path)
        ref = await db.execute(
            select(AIModel.id).where(
                AIModel.company_id == job.company_id,
                AIModel.file_path == job.result_model_path,
            )
        )
        if ref.first() is not None:
            raise BadRequestException(
                detail="Cannot delete weight file: an AI model catalog entry still references it.",
            )
        _safe_rmtree(weights_path)

    if delete_artifacts:
        from app.services.training_run_artifacts_service import (
            training_job_artifact_dir,
        )

        _safe_rmtree(training_job_artifact_dir(job_id))
        _safe_rmtree(training_job_run_dir(job_id))

    await db.delete(job)
    await db.commit()


# ── Phase 2.2: Promote training job → AIModel ─────────────────────────────


async def _resolve_active_algorithm(
    db: AsyncSession,
    algorithm_code: str,
) -> "AlgorithmDefinition":
    from sqlalchemy import select

    from app.models.algorithm import AlgorithmDefinition

    code = (algorithm_code or "").strip()
    if not code:
        raise BadRequestException(detail="algorithm_code is required")
    result = await db.execute(
        select(AlgorithmDefinition).where(AlgorithmDefinition.code == code)
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise BadRequestException(detail=f"Unknown algorithm_code: {code!r}")
    if not row.is_active:
        raise BadRequestException(
            detail=f"Algorithm {code!r} is not active in the catalog"
        )
    return row


async def promote_training_job_to_ai_model(
    db: AsyncSession,
    *,
    job_id: UUID,
    company_id: UUID | None,
    name: str,
    algorithm_code: str,
    model_type: str | None = None,
    version: str | None = None,
    set_active: bool = True,
) -> AIModel:
    """Create an :class:`AIModel` row pointing at ``job.result_model_path``.

    The training worker has already copied the best weights to
    ``MODELS_DIR/custom_<id>.pt``; this helper merely registers it in the
    catalog so pipelines can reference it. Per ``project-overview.mdc``,
    ``AIModel.file_path`` lives under ``/app/models_store/`` and is the same
    path the worker sees on its bind-mounted volume.
    """
    job = await get_training_job(db, job_id, company_id)
    if job.status != "completed":
        raise BadRequestException(detail="Only completed jobs can be promoted")
    if not job.result_model_path:
        raise BadRequestException(detail="Training job has no result_model_path")
    if not name or not name.strip():
        raise BadRequestException(detail="name is required")

    algo = await _resolve_active_algorithm(db, algorithm_code)
    resolved_model_type = (model_type or "").strip() or algo.model_type

    if company_id is None:
        # Superadmin must pin a tenant when promoting
        company_id = job.company_id

    from app.services import model_evaluation_service

    metric_parts = model_evaluation_service.split_training_job_metrics(job.metrics)
    class_list = _class_list_from_job(job)
    config: dict[str, Any] = {
        "promoted_from_training_job": str(job.id),
        "base_model": job.base_model,
        "algorithm_code": algo.code,
        "metrics": metric_parts.get("metrics") or {},
    }
    if class_list:
        config["classes"] = class_list

    model = AIModel(
        company_id=company_id,
        name=name.strip(),
        model_type=resolved_model_type,
        algorithm_code=algo.code,
        file_path=job.result_model_path,
        version=version or f"job-{str(job.id)[:8]}",
        config=config,
        is_active=set_active,
    )
    db.add(model)
    await db.flush()
    await db.refresh(model)

    from app.services.ai_model_versioning import record_version_row

    await record_version_row(
        db,
        ai_model=model,
        file_path=model.file_path,
        source="training_promote",
        label=model.version,
        trained_from_job_id=job.id,
        set_current=True,
        class_list=class_list,
        dataset_version_id=job.dataset_version_id,
    )

    # Dual-write promoted weights to shared ai-core registry when flagged.
    try:
        from app.services import ai_core_registry

        if (
            ai_core_registry.ai_core_registry_enabled()
            and company_id is not None
            and model.version
        ):
            await ai_core_registry.sync_weight(
                company_id=company_id,
                name=model.name,
                version=model.version,
                file_path=model.file_path,
                metrics=metric_parts.get("metrics") or None,
                class_list=class_list,
                activate=True,
            )
    except Exception:  # noqa: BLE001
        logger.warning(
            "ai-core registry sync after training promote failed", exc_info=True
        )

    eval_row = await model_evaluation_service.create_evaluation_from_training_promote(
        db,
        company_id=company_id,
        ai_model_id=model.id,
        job=job,
    )
    if eval_row is not None:
        config["promoted_evaluation_id"] = str(eval_row.id)
        model.config = config
        await db.flush()

    await db.refresh(model)
    return model
