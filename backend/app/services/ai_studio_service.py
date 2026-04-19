import json
import os
import time
import uuid as uuid_mod
from datetime import datetime, timezone
from uuid import UUID

import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, NotFoundException
from app.models.ai_studio import TrainingJob
from app.schemas.ai_studio_schema import TrainingJobCreate

PLAYGROUND_DIR = os.environ.get("PLAYGROUND_DIR", "/app/playground")
TRAINING_QUEUE_KEY = "ai_vision:training_queue"


def _playground_yolo_device() -> str:
    """API containers are usually CPU-only; worker uses GPU."""
    try:
        import torch

        if torch.cuda.is_available():
            return "cuda:0"
    except ImportError:
        pass
    return "cpu"


async def run_playground_inference(
    image_bytes: bytes,
    algorithm_code: str,
    confidence: float,
    model_path: str | None = None,
) -> dict:
    """Run single-image inference synchronously (lightweight, no queue)."""
    start = time.monotonic()

    import cv2

    nparr = np.frombuffer(image_bytes, np.uint8)
    frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if frame is None:
        raise BadRequestException(detail="Invalid image file")

    detections: list[dict] = []
    annotated_url: str | None = None

    try:
        from worker.utils import draw_bounding_boxes

        if algorithm_code in ("insightface", "face_recognition", "face"):
            from worker.models.face_recognizer import FaceRecognizer

            recognizer = FaceRecognizer(model_path=model_path or None, device="cpu")
            recognizer.load()
            detections = recognizer.predict(frame)
            recognizer.unload()
        else:
            from worker.models.yolo_detector import YOLODetector

            detector = YOLODetector(
                model_path=model_path,
                confidence=confidence,
                device=_playground_yolo_device(),
            )
            detector.load()
            detections = detector.predict(frame)
            detector.unload()

        annotated = draw_bounding_boxes(frame, detections)

        os.makedirs(PLAYGROUND_DIR, exist_ok=True)
        fname = f"pg_{uuid_mod.uuid4().hex[:8]}.jpg"
        fpath = os.path.join(PLAYGROUND_DIR, fname)
        cv2.imwrite(fpath, annotated)
        annotated_url = f"/playground/{fname}"
    except ImportError as exc:
        # API image may lack torch/ultralytics/insightface — return demo boxes but still draw/save with OpenCV
        detections = [{"label": "demo_object", "confidence": 0.95, "bbox": [100, 100, 300, 300]}]
        demo_message = (
            "Playground could not load ML dependencies in this API process "
            f"(ImportError: {exc}). Showing placeholder detection."
        )
        try:
            from worker.utils import draw_bounding_boxes

            annotated = draw_bounding_boxes(frame, detections)
            os.makedirs(PLAYGROUND_DIR, exist_ok=True)
            fname = f"pg_{uuid_mod.uuid4().hex[:8]}.jpg"
            fpath = os.path.join(PLAYGROUND_DIR, fname)
            cv2.imwrite(fpath, annotated)
            annotated_url = f"/playground/{fname}"
        except Exception:
            pass

        elapsed = (time.monotonic() - start) * 1000
        return {
            "detections": detections,
            "annotated_image_url": annotated_url,
            "processing_time_ms": round(elapsed, 1),
            "demo_mode": True,
            "demo_message": demo_message,
        }

    elapsed = (time.monotonic() - start) * 1000
    return {
        "detections": detections,
        "annotated_image_url": annotated_url,
        "processing_time_ms": round(elapsed, 1),
        "demo_mode": False,
        "demo_message": None,
    }


def extract_first_frame_jpeg_from_video(video_bytes: bytes) -> bytes:
    """Decode first readable frame from video bytes; return JPEG bytes."""
    import tempfile

    import cv2

    if len(video_bytes) > 80 * 1024 * 1024:
        raise BadRequestException(detail="Video file too large (max 80MB)")
    suffix = ".mp4"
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


async def run_playground_inference_from_video(
    video_bytes: bytes,
    algorithm_code: str,
    confidence: float,
    model_path: str | None = None,
) -> dict:
    image_bytes = extract_first_frame_jpeg_from_video(video_bytes)
    return await run_playground_inference(
        image_bytes, algorithm_code, confidence, model_path=model_path
    )


async def create_training_job(
    db: AsyncSession, data: TrainingJobCreate, company_id: UUID
) -> TrainingJob:
    job = TrainingJob(
        company_id=company_id,
        dataset_id=data.dataset_id,
        base_model=data.base_model,
        config=data.config,
        status="queued",
    )
    db.add(job)
    await db.flush()
    await db.refresh(job)
    return job


async def list_training_jobs(
    db: AsyncSession, company_id: UUID | None
) -> list[TrainingJob]:
    stmt = select(TrainingJob)
    if company_id is not None:
        stmt = stmt.where(TrainingJob.company_id == company_id)
    stmt = stmt.order_by(TrainingJob.created_at.desc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_training_job(
    db: AsyncSession, job_id: UUID, company_id: UUID | None
) -> TrainingJob:
    stmt = select(TrainingJob).where(TrainingJob.id == job_id)
    if company_id is not None:
        stmt = stmt.where(TrainingJob.company_id == company_id)
    result = await db.execute(stmt)
    job = result.scalar_one_or_none()
    if job is None:
        raise NotFoundException(detail="Training job not found")
    return job


async def enqueue_training_job(job: TrainingJob, redis_client) -> None:
    payload = json.dumps({
        "action": "train",
        "job_id": str(job.id),
        "company_id": str(job.company_id),
        "dataset_id": str(job.dataset_id),
        "base_model": job.base_model,
        "config": job.config,
    })
    await redis_client.rpush(TRAINING_QUEUE_KEY, payload)


async def cancel_training_job(
    db: AsyncSession, job_id: UUID, company_id: UUID | None
) -> TrainingJob:
    job = await get_training_job(db, job_id, company_id)
    if job.status not in ("queued", "running"):
        raise BadRequestException(detail="Job cannot be cancelled in current state")
    job.status = "failed"
    job.error_message = "Cancelled by user"
    job.completed_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(job)
    return job
