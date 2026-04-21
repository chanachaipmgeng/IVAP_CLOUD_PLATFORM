from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile

from app.core.dependencies import (
    CurrentUser,
    DBSession,
    RedisClient,
    require_ai_studio_enabled,
    require_role,
)
from app.core.exceptions import BadRequestException
from app.core.limiter import limiter
from app.models.user import User, UserRole
from app.schemas.ai_studio_schema import (
    DatasetCreate,
    DatasetDetailResponse,
    DatasetResponse,
    DatasetZipUploadResponse,
    PlaygroundResult,
    TrainingJobCreate,
    TrainingJobResponse,
)
from app.services import ai_studio_service, dataset_service

router = APIRouter(
    prefix="/ai-studio",
    tags=["AI Studio"],
    dependencies=[Depends(require_ai_studio_enabled)],
)


def _resolve(user: User, company_id: UUID | None = None) -> UUID | None:
    if user.role == UserRole.SUPERADMIN:
        return company_id
    return user.company_id  # type: ignore[return-value]


# ── Playground ──

@router.post("/playground/image", response_model=PlaygroundResult)
@limiter.limit("30/minute")
async def playground_image(
    request: Request,
    current_user: CurrentUser,
    redis: RedisClient,
    file: UploadFile = File(...),
    algorithm_code: str = Form(default="yolov8"),
    confidence: float = Form(default=0.5),
    model_path: str | None = Form(default=None),
):
    image_bytes = await file.read()
    return await ai_studio_service.run_playground_inference_via_worker(
        redis,
        image_bytes,
        algorithm_code,
        confidence,
        model_path=model_path or None,
    )


@router.post("/playground/video", response_model=PlaygroundResult)
@limiter.limit("10/minute")
async def playground_video(
    request: Request,
    current_user: CurrentUser,
    redis: RedisClient,
    file: UploadFile = File(...),
    algorithm_code: str = Form(default="yolov8"),
    confidence: float = Form(default=0.5),
    model_path: str | None = Form(default=None),
):
    """Run playground on the first decoded frame from an uploaded video (mp4/webm/mov)."""
    raw = await file.read()
    return await ai_studio_service.run_playground_inference_from_video(
        redis,
        raw,
        algorithm_code,
        confidence,
        model_path=model_path or None,
        original_filename=file.filename,
        content_type=file.content_type,
    )


# ── Datasets ──

@router.post("/datasets", response_model=DatasetResponse, status_code=201)
async def create_dataset(
    data: DatasetCreate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
):
    company_id = _resolve(current_user)
    return await dataset_service.create_dataset(db, data, company_id)


@router.get("/datasets", response_model=list[DatasetResponse])
async def list_datasets(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    return await dataset_service.list_datasets(db, resolved)


@router.get("/datasets/{dataset_id}", response_model=DatasetDetailResponse)
async def get_dataset(
    dataset_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    return await dataset_service.get_dataset(db, dataset_id, resolved)


@router.post("/datasets/{dataset_id}/images", status_code=201)
async def upload_dataset_images(
    dataset_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    files: list[UploadFile] = File(...),
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    images = await dataset_service.add_images_to_dataset(db, dataset_id, resolved, files)
    return {"uploaded": len(images)}


@router.post(
    "/datasets/{dataset_id}/yolo-zip",
    response_model=DatasetZipUploadResponse,
    status_code=201,
)
@limiter.limit("5/minute")
async def upload_dataset_yolo_zip(
    request: Request,
    dataset_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    file: UploadFile = File(...),
    company_id: UUID | None = Query(default=None),
):
    """Upload a ZIP (YOLO / Roboflow layout: data.yaml, train|valid|test, images+labels). Replaces prior files in dataset storage."""
    fn = (file.filename or "").lower()
    if not fn.endswith(".zip"):
        raise BadRequestException(detail="File must be a .zip archive")
    resolved = _resolve(current_user, company_id)
    raw = await file.read()
    extracted, image_count = await dataset_service.add_yolo_zip_to_dataset(
        db, dataset_id, resolved, raw
    )
    return DatasetZipUploadResponse(extracted_files=extracted, image_count=image_count)


@router.delete("/datasets/{dataset_id}", status_code=204)
async def delete_dataset(
    dataset_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    await dataset_service.delete_dataset(db, dataset_id, resolved)


# ── Training ──

@router.post("/train", response_model=TrainingJobResponse, status_code=201)
async def create_training_job(
    data: TrainingJobCreate,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    job = await ai_studio_service.create_training_job(db, data, resolved)
    await ai_studio_service.enqueue_training_job(job, redis)
    return job


@router.get("/train", response_model=list[TrainingJobResponse])
async def list_training_jobs(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    return await ai_studio_service.list_training_jobs(db, resolved)


@router.get("/train/{job_id}", response_model=TrainingJobResponse)
async def get_training_job(
    job_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    return await ai_studio_service.get_training_job(db, job_id, resolved)


@router.post("/train/{job_id}/cancel", response_model=TrainingJobResponse)
async def cancel_training_job(
    job_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    return await ai_studio_service.cancel_training_job(db, job_id, resolved)
