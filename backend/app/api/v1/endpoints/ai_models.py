"""Tenant-scoped AI model listing for pipelines and UI."""

from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile, status

from app.core.dependencies import DBSession, RedisClient, require_permission
from app.core.dependencies import (
    resolve_tenant_company_id_strict as _resolve_company_id,
)
from app.core.exceptions import BadRequestException, NotFoundException
from app.models.user import User
from app.schemas.model_evaluation_schema import (
    EvaluationCreate,
    EvaluationListResponse,
    EvaluationResponse,
)
from app.schemas.vision_schema import (
    AIModelListItemResponse,
    AIModelResponse,
    AIModelRollbackRequest,
    AIModelStatsResponse,
    AIModelUpdate,
    AIModelUploadWeightResponse,
    AIModelVersionCompareResponse,
    AIModelVersionsResponse,
)
from app.services import (
    ai_model_list_service,
    ai_model_stats_service,
    camera_service,
    model_evaluation_service,
    model_version_compare_service,
    superadmin_service,
)
from app.utils.upload_validation import read_capped

router = APIRouter(prefix="/ai-models", tags=["AI Models"])

_MAX_WEIGHT_UPLOAD_BYTES = 512 * 1024 * 1024


@router.get("", response_model=list[AIModelListItemResponse])
async def list_company_ai_models(
    db: DBSession,
    current_user: User = Depends(require_permission("models:read")),
    company_id: UUID | None = Query(
        default=None, description="Required when caller is superadmin"
    ),
):
    cid = _resolve_company_id(current_user, company_id)
    return await ai_model_list_service.list_ai_models_for_api(db, cid)


@router.post("/upload-weight", response_model=AIModelUploadWeightResponse)
async def upload_company_model_weight(
    file: UploadFile = File(...),
    current_user: User = Depends(require_permission("models:write")),
    company_id: UUID | None = Query(
        default=None, description="Required when caller is superadmin"
    ),
):
    """อัปโหลดน้ำหนัก (ชื่อไฟล์ unique) — ใช้โฟลเดอร์เดียวกับ superadmin mount ``/app/models_store``."""
    _resolve_company_id(current_user, company_id)
    raw = await read_capped(file, _MAX_WEIGHT_UPLOAD_BYTES, "Model weight")
    return await superadmin_service.upload_global_model_weight(raw, file.filename)


@router.get("/{model_id}/stats", response_model=AIModelStatsResponse)
async def get_ai_model_stats(
    model_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("models:read")),
    company_id: UUID | None = Query(
        default=None, description="Required when caller is superadmin"
    ),
    days: int = Query(default=30, ge=1, le=365),
):
    cid = _resolve_company_id(current_user, company_id)
    return await ai_model_stats_service.get_ai_model_stats(db, cid, model_id, days=days)


@router.get("/{model_id}/versions", response_model=AIModelVersionsResponse)
async def get_company_ai_model_versions(
    model_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("models:read")),
    company_id: UUID | None = Query(
        default=None, description="Required when caller is superadmin"
    ),
):
    cid = _resolve_company_id(current_user, company_id)
    return await camera_service.get_ai_model_versions(db, model_id, cid)


@router.post(
    "/{model_id}/versions/compare",
    response_model=AIModelVersionCompareResponse,
)
async def compare_company_ai_model_versions(
    model_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("models:read")),
    company_id: UUID | None = Query(
        default=None, description="Required when caller is superadmin"
    ),
):
    """Compare the newest candidate version with the active version on core."""
    cid = _resolve_company_id(current_user, company_id)
    return await model_version_compare_service.compare_candidate_with_active(
        db, model_id, cid
    )


@router.put("/{model_id}", response_model=AIModelResponse)
async def update_company_ai_model(
    model_id: UUID,
    data: AIModelUpdate,
    db: DBSession,
    current_user: User = Depends(require_permission("models:write")),
    company_id: UUID | None = Query(
        default=None, description="Required when caller is superadmin"
    ),
):
    cid = _resolve_company_id(current_user, company_id)
    return await camera_service.update_ai_model(
        db, model_id, data, cid, user_id=current_user.id
    )


@router.post("/{model_id}/rollback", response_model=AIModelResponse)
async def rollback_company_ai_model(
    model_id: UUID,
    body: AIModelRollbackRequest,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("models:write")),
    company_id: UUID | None = Query(
        default=None, description="Required when caller is superadmin"
    ),
):
    """Rollback น้ำหนัก AI model ไปยัง version ก่อนหน้า.

    Optional: ``restart_pipelines=true`` เพื่อ stop → re-start pipeline ที่ใช้ model นี้อยู่.
    """
    from sqlalchemy import select

    from app.models.vision import Pipeline
    from app.services.ai_model_versioning import rollback_to_version
    from app.services.redis_service import RedisService

    cid = _resolve_company_id(current_user, company_id)
    model = await camera_service.get_ai_model(db, model_id, cid)

    ok = rollback_to_version(
        model,
        body.target_file_path,
        changed_by_user_id=current_user.id,
    )
    if not ok:
        raise BadRequestException(
            detail="Target file path not found in version history"
        )

    await db.flush()
    await db.refresh(model)

    # Optionally restart running pipelines that use this model
    if body.restart_pipelines:
        pipe_stmt = select(Pipeline).where(
            Pipeline.model_id == model_id,
            Pipeline.status == "running",
        )
        pipe_result = await db.execute(pipe_stmt)
        running_pipes = list(pipe_result.scalars().all())
        if running_pipes:
            svc = RedisService(redis)
            for pipe in running_pipes:
                await svc.enqueue_task({"action": "stop", "pipeline_id": str(pipe.id)})
            for pipe in running_pipes:
                await svc.enqueue_task({"action": "start", "pipeline_id": str(pipe.id)})

    return model


# ── Phase 1.2: Model evaluation ────────────────────────────────────────────


@router.post(
    "/{model_id}/evaluate",
    response_model=EvaluationResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_model_evaluation(
    model_id: UUID,
    body: EvaluationCreate,
    db: DBSession,
    redis: RedisClient,
    current_user: User = Depends(require_permission("models:write")),
    company_id: UUID | None = Query(
        default=None, description="Required when caller is superadmin"
    ),
):
    """Queue a model evaluation against a chosen dataset.

    Worker จะ consume ``ai_vision:evaluation_queue`` แล้วรัน Ultralytics
    ``model.val()`` พร้อมเก็บ per-class metrics + confusion matrix.
    """
    cid = _resolve_company_id(current_user, company_id)
    try:
        row = await model_evaluation_service.create_evaluation(
            db,
            company_id=cid,
            ai_model_id=model_id,
            dataset_id=body.dataset_id,
            dataset_version_id=body.dataset_version_id,
            split=body.split,
            notes=body.notes,
            evaluator_user_id=current_user.id,
            redis=redis,
        )
    except ValueError as exc:
        raise BadRequestException(detail=str(exc)) from exc
    return row


@router.get("/{model_id}/evaluations", response_model=EvaluationListResponse)
async def list_model_evaluations(
    model_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("models:read")),
    company_id: UUID | None = Query(
        default=None, description="Required when caller is superadmin"
    ),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status_filter: str | None = Query(default=None, alias="status"),
):
    cid = _resolve_company_id(current_user, company_id)
    items, total = await model_evaluation_service.list_evaluations(
        db,
        company_id=cid,
        ai_model_id=model_id,
        status=status_filter,
        skip=skip,
        limit=limit,
    )
    return EvaluationListResponse(
        items=[EvaluationResponse.model_validate(r) for r in items], total=total
    )


@router.get("/evaluations/{evaluation_id}", response_model=EvaluationResponse)
async def get_evaluation_detail(
    evaluation_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_permission("models:read")),
    company_id: UUID | None = Query(
        default=None, description="Required when caller is superadmin"
    ),
):
    cid = _resolve_company_id(current_user, company_id)
    row = await model_evaluation_service.get_evaluation(
        db, company_id=cid, evaluation_id=evaluation_id
    )
    if row is None:
        raise NotFoundException(detail="evaluation_not_found")
    return row
