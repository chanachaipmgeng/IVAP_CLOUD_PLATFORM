import json
import mimetypes
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response

from app.core.config import get_settings
from app.core.dependencies import (
    CurrentUser,
    DBSession,
    RedisClient,
    require_ai_studio_enabled,
    require_permission,
)
from app.core.dependencies import (
    resolve_tenant_company_id as _resolve,
)
from app.core.exceptions import BadRequestException
from app.core.limiter import limiter
from app.models.user import User
from app.schemas.ai_studio_schema import (
    AnnotationResponse,
    AnnotationUpdateRequest,
    AutoLabelJobResponse,
    AutoLabelRequest,
    DatasetClassesResponse,
    DatasetClassesUpdate,
    DatasetCreate,
    DatasetDetailResponse,
    DatasetResponse,
    DatasetStatsResponse,
    DatasetVersionCreate,
    DatasetVersionResponse,
    DatasetZipUploadResponse,
    ModelCompareResponse,
    PlaygroundHistoryResponse,
    PlaygroundModelPreviewResponse,
    PlaygroundResult,
    PlaygroundStatusResponse,
    PromoteTrainingJobRequest,
    SaveToDatasetRequest,
    SaveToDatasetResponse,
    TrainingJobCreate,
    TrainingJobResponse,
    TrainingResultsCurveResponse,
    TrainingResultsSeries,
    TrainingRunArtifactItem,
    TrainingRunArtifactsResponse,
)
from app.schemas.vision_schema import AIModelResponse
from app.services import (
    ai_studio_service,
    dataset_format_converters,
    dataset_service,
    model_compare_service,
    playground_service,
    training_run_artifacts_service,
)
from app.utils.upload_validation import (
    read_capped,
    read_video_upload,
    validate_image_upload,
)

router = APIRouter(
    prefix="/ai-studio",
    tags=["AI Studio"],
    dependencies=[Depends(require_ai_studio_enabled)],
)


# ── Playground ──


@router.get("/playground/status", response_model=PlaygroundStatusResponse)
async def playground_status(
    redis: RedisClient,
    current_user: CurrentUser,
):
    """Queue depth and inference worker availability for the Playground UI."""
    _ = current_user
    return await playground_service.get_playground_status(redis)


@router.get("/playground/history", response_model=PlaygroundHistoryResponse)
async def playground_history(
    redis: RedisClient,
    current_user: CurrentUser,
    limit: int = Query(15, ge=1, le=25),
):
    """Recent playground runs for the current tenant (Redis, last 7 days)."""
    return await playground_service.list_playground_history(
        redis, current_user.company_id, limit=limit
    )


@router.get("/playground/model-preview", response_model=PlaygroundModelPreviewResponse)
async def playground_model_preview(
    db: DBSession,
    current_user: CurrentUser,
    model_path: str | None = Query(default=None),
    algorithm_code: str = Query(default="yolov8"),
):
    """Validation metrics for the selected company weight (before running inference)."""
    return await playground_service.get_model_preview(
        db,
        current_user.company_id,
        model_path=model_path or None,
        algorithm_code=algorithm_code,
    )


@router.post("/playground/image", response_model=PlaygroundResult)
@limiter.limit("30/minute")
async def playground_image(
    request: Request,
    response: Response,
    current_user: CurrentUser,
    db: DBSession,
    redis: RedisClient,
    file: UploadFile = File(...),
    algorithm_code: str = Form(default="yolov8"),
    confidence: float = Form(default=0.5),
    model_path: str | None = Form(default=None),
    source_kind: str = Form(default="image"),
):
    image_bytes = await validate_image_upload(file)
    sk = source_kind if source_kind in ("image", "webcam", "camera") else "image"
    raw = await ai_studio_service.run_playground_inference_via_worker(
        redis,
        image_bytes,
        algorithm_code,
        confidence,
        model_path=model_path or None,
        db=db,
        company_id=current_user.company_id,
        source_kind=sk,
        file_size_bytes=len(image_bytes),
        original_filename=file.filename,
    )
    return PlaygroundResult.model_validate(raw)


@router.post("/playground/video", response_model=PlaygroundResult)
@limiter.limit("10/minute")
async def playground_video(
    request: Request,
    response: Response,
    current_user: CurrentUser,
    db: DBSession,
    redis: RedisClient,
    file: UploadFile = File(...),
    algorithm_code: str = Form(default="yolov8"),
    confidence: float = Form(default=0.5),
    model_path: str | None = Form(default=None),
):
    """Run playground on the first decoded frame from an uploaded video (mp4/webm/mov)."""
    raw = await read_video_upload(file)
    out = await ai_studio_service.run_playground_inference_from_video(
        redis,
        raw,
        algorithm_code,
        confidence,
        model_path=model_path or None,
        db=db,
        company_id=current_user.company_id,
        original_filename=file.filename,
        content_type=file.content_type,
    )
    return PlaygroundResult.model_validate(out)


# ── Model compare ──


@router.get("/models/compare", response_model=ModelCompareResponse)
async def compare_models(
    db: DBSession,
    left_id: UUID = Query(...),
    right_id: UUID = Query(...),
    current_user: User = Depends(require_permission("ai_studio:read")),
    company_id: UUID | None = Query(default=None),
):
    """Side-by-side latest completed evaluations for two tenant models."""
    resolved = _resolve(current_user, company_id)
    return await model_compare_service.compare_models(
        db, company_id=resolved, left_id=left_id, right_id=right_id
    )


# ── Datasets ──


@router.post("/datasets", response_model=DatasetResponse, status_code=201)
async def create_dataset(
    data: DatasetCreate,
    db: DBSession,
    current_user: User = Depends(require_permission("ai_studio:write")),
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
    return await dataset_service.list_datasets_for_api(db, resolved)


@router.get("/datasets/{dataset_id}", response_model=DatasetDetailResponse)
async def get_dataset(
    dataset_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    return await dataset_service.get_dataset_for_api(db, dataset_id, resolved)


@router.post("/datasets/{dataset_id}/images", status_code=201)
async def upload_dataset_images(
    dataset_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("ai_studio:write")),
    files: list[UploadFile] = File(...),
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    images = await dataset_service.add_images_to_dataset(
        db, dataset_id, resolved, files
    )
    return {"uploaded": len(images)}


@router.post(
    "/datasets/{dataset_id}/yolo-zip",
    response_model=DatasetZipUploadResponse,
    status_code=201,
)
@limiter.limit("5/minute")
async def upload_dataset_yolo_zip(
    request: Request,
    response: Response,
    dataset_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("ai_studio:write")),
    file: UploadFile = File(...),
    company_id: UUID | None = Query(default=None),
):
    """Upload a ZIP (YOLO / Roboflow layout: data.yaml, train|valid|test, images+labels). Replaces prior files in dataset storage."""
    from app.services.dataset_service import (
        DATASET_ZIP_MAX_BYTES,
        dataset_zip_max_bytes_label,
    )

    fn = (file.filename or "").lower()
    if not fn.endswith(".zip"):
        raise BadRequestException(detail="File must be a .zip archive")
    cl = request.headers.get("content-length")
    if cl:
        try:
            if int(cl) > DATASET_ZIP_MAX_BYTES:
                raise BadRequestException(
                    detail=f"ZIP file too large (maximum {dataset_zip_max_bytes_label()})",
                )
        except ValueError:
            pass
    resolved = _resolve(current_user, company_id)
    raw = await read_capped(
        file, get_settings().MAX_UPLOAD_VIDEO_MB * 1024 * 1024, "Dataset ZIP"
    )
    extracted, image_count = await dataset_service.add_yolo_zip_to_dataset(
        db, dataset_id, resolved, raw, created_by=current_user.id
    )
    versions = await dataset_service.list_dataset_versions(db, dataset_id, resolved)
    latest = versions[0] if versions else None
    return DatasetZipUploadResponse(
        extracted_files=extracted,
        image_count=image_count,
        version_id=latest.id if latest else None,
        version_label=latest.version_label if latest else None,
    )


@router.get(
    "/datasets/{dataset_id}/versions",
    response_model=list[DatasetVersionResponse],
)
async def list_dataset_versions(
    dataset_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("ai_studio:read")),
    company_id: UUID | None = Query(default=None),
):
    """Phase 3.6 — list immutable dataset snapshots."""
    resolved = _resolve(current_user, company_id)
    versions = await dataset_service.list_dataset_versions(db, dataset_id, resolved)
    return [DatasetVersionResponse.model_validate(v) for v in versions]


@router.post(
    "/datasets/{dataset_id}/versions",
    response_model=DatasetVersionResponse,
    status_code=201,
)
async def create_dataset_version(
    dataset_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("ai_studio:write")),
    company_id: UUID | None = Query(default=None),
    body: DatasetVersionCreate | None = None,
):
    """Snapshot the current working copy into an immutable dataset version."""
    resolved = _resolve(current_user, company_id)
    source = (body.source if body else "manual") or "manual"
    row = await dataset_service.snapshot_dataset_version(
        db,
        dataset_id,
        resolved,
        created_by=current_user.id,
        source=source,
    )
    return DatasetVersionResponse.model_validate(row)


@router.post(
    "/datasets/{dataset_id}/versions/{version_id}/restore",
    response_model=DatasetVersionResponse,
)
async def restore_dataset_version(
    dataset_id: UUID,
    version_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("ai_studio:write")),
    company_id: UUID | None = Query(default=None),
):
    """Snapshot the working copy, then restore files from an immutable version."""
    resolved = _resolve(current_user, company_id)
    row = await dataset_service.restore_dataset_version(
        db,
        dataset_id,
        version_id,
        resolved,
        created_by=current_user.id,
    )
    return DatasetVersionResponse.model_validate(row)


@router.get(
    "/datasets/{dataset_id}/classes",
    response_model=DatasetClassesResponse,
)
async def get_dataset_classes(
    dataset_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("ai_studio:read")),
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    names = await dataset_service.get_dataset_classes(db, dataset_id, resolved)
    return DatasetClassesResponse(names=names)


@router.put(
    "/datasets/{dataset_id}/classes",
    response_model=DatasetClassesResponse,
)
async def update_dataset_classes(
    dataset_id: UUID,
    body: DatasetClassesUpdate,
    db: DBSession,
    current_user: User = Depends(require_permission("ai_studio:write")),
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    names = await dataset_service.update_dataset_classes(
        db, dataset_id, resolved, body.names
    )
    return DatasetClassesResponse(names=names)


# ── Phase 3.8 — Dataset format converters ──────────────────────────────────


@router.post("/datasets/{dataset_id}/import")
async def import_dataset_format(
    dataset_id: UUID,
    db: DBSession,
    format: str = Query(..., description="coco | voc | labelme | cvat"),
    current_user: User = Depends(require_permission("ai_studio:write")),
    company_id: UUID | None = Query(default=None),
    file: UploadFile = File(...),
):
    """Import annotations from a third-party format into an existing dataset."""
    resolved = _resolve(current_user, company_id)
    raw = await read_capped(file, 32 * 1024 * 1024, "Annotation import")
    return await dataset_service.import_dataset_format(
        db,
        dataset_id=dataset_id,
        company_id=resolved,
        format_name=format,
        file_bytes=raw,
    )


@router.get("/datasets/{dataset_id}/export")
async def export_dataset_format(
    dataset_id: UUID,
    db: DBSession,
    format: str = Query(..., description="coco | voc"),
    current_user: User = Depends(require_permission("ai_studio:read")),
    company_id: UUID | None = Query(default=None),
):
    """Export dataset annotations in the requested format."""
    resolved = _resolve(current_user, company_id)
    body, mime, filename = await dataset_service.export_dataset_format(
        db,
        dataset_id=dataset_id,
        company_id=resolved,
        format_name=format,
    )
    return Response(
        content=body,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/datasets/import/formats")
async def list_supported_import_formats() -> dict:
    return {
        "import": sorted(dataset_format_converters.SUPPORTED_IMPORT_FORMATS),
        "export": sorted(dataset_format_converters.SUPPORTED_EXPORT_FORMATS),
    }


@router.delete("/datasets/{dataset_id}", status_code=204)
async def delete_dataset(
    dataset_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("ai_studio:write")),
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    await dataset_service.delete_dataset(db, dataset_id, resolved)


# ── Phase 2.1: Annotation editor + Phase 2.7: stats + Phase 3.8: auto-label


@router.get("/dataset-images/{image_id}/file")
async def get_dataset_image_file(
    image_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("ai_studio:read")),
    company_id: UUID | None = Query(default=None),
):
    """Serve a dataset image for the annotation editor and gallery."""
    resolved = _resolve(current_user, company_id)
    path = await dataset_service.get_dataset_image_file(db, image_id, resolved)
    media = mimetypes.guess_type(path)[0] or "application/octet-stream"
    return FileResponse(path, media_type=media)


@router.patch(
    "/dataset-images/{image_id}/annotations",
    response_model=AnnotationResponse,
)
async def update_dataset_image_annotations(
    image_id: UUID,
    body: AnnotationUpdateRequest,
    db: DBSession,
    current_user: User = Depends(require_permission("ai_studio:write")),
    company_id: UUID | None = Query(default=None),
):
    """Persist YOLO bbox annotations for a dataset image (Phase 2.1).

    Writes JSONB into ``dataset_images.annotations`` *and* mirrors the labels
    to a ``.txt`` next to the image on disk so the training worker can consume
    them as-is.
    """
    resolved = _resolve(current_user, company_id)
    row = await dataset_service.update_image_annotations(
        db,
        image_id=image_id,
        company_id=resolved,
        annotations=[a.model_dump() for a in body.annotations],
        width=body.width,
        height=body.height,
    )
    return AnnotationResponse.model_validate(row)


@router.get(
    "/datasets/{dataset_id}/stats",
    response_model=DatasetStatsResponse,
)
async def get_dataset_stats(
    dataset_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    """Class distribution + train/val/test split summary (Phase 2.7)."""
    resolved = _resolve(current_user, company_id)
    return await dataset_service.get_dataset_stats(db, dataset_id, resolved)


@router.post(
    "/datasets/{dataset_id}/save-image",
    response_model=SaveToDatasetResponse,
    status_code=201,
)
async def save_image_to_dataset(
    dataset_id: UUID,
    body: SaveToDatasetRequest,
    db: DBSession,
    current_user: User = Depends(require_permission("ai_studio:write")),
    company_id: UUID | None = Query(default=None),
):
    """Phase 2.6 — copy a snapshot/clip/playground image into a dataset.

    Used by Playground → "Save to dataset", Events → "Save for training",
    and Playback → "Save current frame" so reviewers can grow a dataset
    from their daily reviewing workflow.
    """
    resolved = _resolve(current_user, company_id)
    img = await dataset_service.copy_external_image_into_dataset(
        db,
        dataset_id=dataset_id,
        company_id=resolved,
        source_path=body.source_path,
        label=body.label,
        suggested_annotations=[a.model_dump() for a in body.suggested_annotations]
        if body.suggested_annotations
        else None,
    )
    return SaveToDatasetResponse(
        dataset_id=dataset_id,
        image_id=img.id,
        file_path=img.file_path,
    )


@router.post(
    "/datasets/{dataset_id}/auto-label",
    response_model=AutoLabelJobResponse,
    status_code=202,
)
async def queue_auto_label_job(
    dataset_id: UUID,
    body: AutoLabelRequest,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("ai_studio:write")),
    company_id: UUID | None = Query(default=None),
):
    """Queue a YOLO auto-labeling pass on un-annotated dataset images (Phase 3.8)."""
    resolved = _resolve(current_user, company_id)
    return await dataset_service.queue_auto_label(
        db,
        dataset_id=dataset_id,
        company_id=resolved,
        ai_model_id=body.ai_model_id,
        confidence_threshold=body.confidence_threshold,
        redis=redis,
    )


# ── Training ──


@router.post("/train", response_model=TrainingJobResponse, status_code=201)
async def create_training_job(
    data: TrainingJobCreate,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("ai_studio:write")),
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    job = await ai_studio_service.create_training_job(
        db, data, resolved, created_by=current_user.id
    )
    await ai_studio_service.enqueue_training_job(job, redis)
    responses = await ai_studio_service.training_job_responses(db, [job])
    return responses[0]


@router.get("/train", response_model=list[TrainingJobResponse])
async def list_training_jobs(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    jobs = await ai_studio_service.list_training_jobs(db, resolved)
    return await ai_studio_service.training_job_responses(db, jobs)


@router.get("/train/{job_id}", response_model=TrainingJobResponse)
async def get_training_job(
    job_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    job = await ai_studio_service.get_training_job(db, job_id, resolved)
    responses = await ai_studio_service.training_job_responses(db, [job])
    return responses[0]


@router.delete("/train/{job_id}", status_code=204)
async def delete_training_job(
    job_id: UUID,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("ai_studio:write")),
    company_id: UUID | None = Query(default=None),
    delete_artifacts: bool = Query(
        True,
        description="Remove MODEL_ARTIFACTS_DIR/<job_id> and YOLO _train_runs/<job_id> on disk.",
    ),
    delete_weights: bool = Query(
        False,
        description="Also remove result_model_path (.pt). Blocked when an AIModel still references it.",
    ),
):
    """Delete a completed or failed training job (not queued/running)."""
    resolved = _resolve(current_user, company_id)
    await ai_studio_service.delete_training_job(
        db,
        job_id,
        resolved,
        delete_artifacts=delete_artifacts,
        delete_weights=delete_weights,
    )
    await redis.delete(f"ai_vision:training_progress:{job_id}")


@router.post("/train/{job_id}/cancel", response_model=TrainingJobResponse)
async def cancel_training_job(
    job_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("ai_studio:write")),
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    job = await ai_studio_service.cancel_training_job(db, job_id, resolved)
    responses = await ai_studio_service.training_job_responses(db, [job])
    return responses[0]


@router.post("/train/{job_id}/resume", response_model=TrainingJobResponse)
async def resume_training_run(
    job_id: UUID,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("ai_studio:write")),
    company_id: UUID | None = Query(default=None),
):
    """Continue an interrupted/failed YOLO run from ``last.pt`` (same ``job_id`` / run folder)."""
    resolved = _resolve(current_user, company_id)
    job = await ai_studio_service.resume_training_job(db, job_id, resolved)
    await ai_studio_service.enqueue_training_job(job, redis, resume=True)
    responses = await ai_studio_service.training_job_responses(db, [job])
    return responses[0]


@router.get("/train/{job_id}/progress")
async def get_training_job_progress(
    job_id: UUID,
    redis: RedisClient,
    current_user: CurrentUser,
    db: DBSession,
    company_id: UUID | None = Query(default=None),
):
    """Phase 2.2 — Latest progress snapshot for ``job_id`` from Redis cache.

    Used by the Training Detail page to bootstrap the UI before subscribing to
    the live WS log stream. Cache key is ``ai_vision:training_progress:{id}``.
    """
    resolved = _resolve(current_user, company_id)
    # Tenant guard
    await ai_studio_service.get_training_job(db, job_id, resolved)
    key = f"ai_vision:training_progress:{job_id}"
    raw = await redis.get(key)
    if not raw:
        return {"job_id": str(job_id), "progress": None, "status": None}
    try:
        return json.loads(raw)
    except Exception:
        return {"job_id": str(job_id), "raw": raw}


@router.get(
    "/train/{job_id}/run-artifacts", response_model=TrainingRunArtifactsResponse
)
async def get_training_run_artifacts(
    job_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    """List persisted Ultralytics artifacts + parsed ``results.csv`` curve for charts."""
    resolved = _resolve(current_user, company_id)
    job = await ai_studio_service.get_training_job(db, job_id, resolved)
    dataset_name = (
        (job.dataset.name if job.dataset and job.dataset.name else None)
        or job.dataset_name_snapshot
        or "Dataset (removed)"
    )
    version_label = (
        job.dataset_version.version_label if job.dataset_version else None
    ) or job.dataset_version_label_snapshot
    dataset_removed = job.dataset_id is None and bool(
        job.dataset_name_snapshot or dataset_name != "Dataset (removed)"
    )
    raw_curve = training_run_artifacts_service.build_results_curve(job_id)
    curve = None
    if raw_curve:
        curve = TrainingResultsCurveResponse(
            epochs=raw_curve["epochs"],
            series=[
                TrainingResultsSeries(
                    name=s["name"],
                    key=s["key"],
                    values=s["values"],
                )
                for s in raw_curve["series"]
            ],
        )
    artifacts = [
        TrainingRunArtifactItem(name=a["name"], kind=a["kind"])
        for a in training_run_artifacts_service.list_training_artifacts(job_id)
    ]
    return TrainingRunArtifactsResponse(
        job_id=job_id,
        dataset_id=job.dataset_id,
        dataset_name=dataset_name,
        dataset_removed=dataset_removed,
        dataset_version_id=job.dataset_version_id,
        dataset_version_label=version_label,
        curve=curve,
        artifacts=artifacts,
    )


@router.get("/train/{job_id}/artifacts/{filename}")
async def download_training_artifact(
    job_id: UUID,
    filename: str,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    """Download a single training-run artifact (tenant-scoped, allowlisted filenames)."""
    resolved = _resolve(current_user, company_id)
    await ai_studio_service.get_training_job(db, job_id, resolved)
    path = training_run_artifacts_service.resolve_training_artifact_path(
        job_id, filename
    )
    if not path:
        from app.core.exceptions import NotFoundException

        raise NotFoundException(detail="Artifact not found")
    media_type, _ = mimetypes.guess_type(path)
    return FileResponse(
        path, media_type=media_type or "application/octet-stream", filename=filename
    )


@router.post("/train/{job_id}/promote", response_model=AIModelResponse, status_code=201)
async def promote_training_job(
    job_id: UUID,
    body: PromoteTrainingJobRequest,
    db: DBSession,
    current_user: User = Depends(require_permission("ai_studio:write")),
    company_id: UUID | None = Query(default=None),
):
    """Phase 2.2 — Register the result weights as a new ``AIModel`` row.

    The training worker has already copied ``best.pt`` into
    ``MODELS_DIR/custom_<id>.pt``. This endpoint adds the catalog entry so
    pipelines can select it (and dataset/algorithm wiring stays intact).

    Also snapshots validation metrics into ``model_evaluations`` (per-class,
    confusion matrix, scalar mAP/P/R) and sets ``config.promoted_evaluation_id``.
    """
    resolved = _resolve(current_user, company_id)
    return await ai_studio_service.promote_training_job_to_ai_model(
        db,
        job_id=job_id,
        company_id=resolved,
        name=body.name,
        algorithm_code=body.algorithm_code,
        model_type=body.model_type,
        version=body.version,
        set_active=body.set_active,
    )
