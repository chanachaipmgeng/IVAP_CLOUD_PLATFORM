from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.dependencies import CurrentUser, DBSession, RedisClient, require_role
from app.models.user import User, UserRole
from app.schemas.vision_schema import (
    AIModelCreate,
    AIModelResponse,
    AIModelUpdate,
    CameraCreate,
    CameraResponse,
    CameraUpdate,
    PipelineCreate,
    PipelineResponse,
    PipelineUpdate,
)
from app.services import camera_service
from app.services.redis_service import RedisService

router = APIRouter(tags=["Vision"])


def _get_company_id(user: User) -> UUID:
    if user.role == UserRole.SUPERADMIN:
        return None  # type: ignore[return-value]
    return user.company_id  # type: ignore[return-value]


# ── Camera ──

@router.post("/cameras", response_model=CameraResponse, status_code=201)
async def create_camera(
    data: CameraCreate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
):
    return await camera_service.create_camera(db, data, current_user)


@router.get("/cameras", response_model=list[CameraResponse])
async def list_cameras(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = None,
):
    resolved = company_id if current_user.role == UserRole.SUPERADMIN else current_user.company_id
    return await camera_service.list_cameras(db, resolved)


@router.get("/cameras/{camera_id}", response_model=CameraResponse)
async def get_camera(
    camera_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = None,
):
    resolved = company_id if current_user.role == UserRole.SUPERADMIN else current_user.company_id
    return await camera_service.get_camera(db, camera_id, resolved)


@router.put("/cameras/{camera_id}", response_model=CameraResponse)
async def update_camera(
    camera_id: UUID,
    data: CameraUpdate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    resolved = company_id if current_user.role == UserRole.SUPERADMIN else current_user.company_id
    return await camera_service.update_camera(db, camera_id, data, resolved)


@router.delete("/cameras/{camera_id}", status_code=204)
async def delete_camera(
    camera_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    resolved = company_id if current_user.role == UserRole.SUPERADMIN else current_user.company_id
    await camera_service.delete_camera(db, camera_id, resolved)


# ── AI Model ──

@router.post("/ai-models", response_model=AIModelResponse, status_code=201)
async def create_ai_model(
    data: AIModelCreate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
):
    return await camera_service.create_ai_model(db, data, current_user)


@router.get("/ai-models", response_model=list[AIModelResponse])
async def list_ai_models(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = None,
):
    resolved = company_id if current_user.role == UserRole.SUPERADMIN else current_user.company_id
    return await camera_service.list_ai_models(db, resolved)


@router.get("/ai-models/{model_id}", response_model=AIModelResponse)
async def get_ai_model(
    model_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = None,
):
    resolved = company_id if current_user.role == UserRole.SUPERADMIN else current_user.company_id
    return await camera_service.get_ai_model(db, model_id, resolved)


@router.put("/ai-models/{model_id}", response_model=AIModelResponse)
async def update_ai_model(
    model_id: UUID,
    data: AIModelUpdate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    resolved = company_id if current_user.role == UserRole.SUPERADMIN else current_user.company_id
    return await camera_service.update_ai_model(db, model_id, data, resolved)


# ── Pipeline ──

@router.post("/pipelines", response_model=PipelineResponse, status_code=201)
async def create_pipeline(
    data: PipelineCreate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
):
    return await camera_service.create_pipeline(db, data, current_user)


@router.get("/pipelines", response_model=list[PipelineResponse])
async def list_pipelines(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = None,
):
    resolved = company_id if current_user.role == UserRole.SUPERADMIN else current_user.company_id
    return await camera_service.list_pipelines(db, resolved)


@router.get("/pipelines/{pipeline_id}", response_model=PipelineResponse)
async def get_pipeline(
    pipeline_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = None,
):
    resolved = company_id if current_user.role == UserRole.SUPERADMIN else current_user.company_id
    return await camera_service.get_pipeline(db, pipeline_id, resolved)


@router.put("/pipelines/{pipeline_id}", response_model=PipelineResponse)
async def update_pipeline(
    pipeline_id: UUID,
    data: PipelineUpdate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    resolved = company_id if current_user.role == UserRole.SUPERADMIN else current_user.company_id
    return await camera_service.update_pipeline(db, pipeline_id, data, resolved)


@router.post("/pipelines/{pipeline_id}/start", response_model=PipelineResponse)
async def start_pipeline(
    pipeline_id: UUID,
    db: DBSession,
    redis_client: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    resolved = company_id if current_user.role == UserRole.SUPERADMIN else current_user.company_id
    redis_svc = RedisService(redis_client)
    return await camera_service.start_pipeline(db, pipeline_id, resolved, redis_svc)


@router.post("/pipelines/{pipeline_id}/stop", response_model=PipelineResponse)
async def stop_pipeline(
    pipeline_id: UUID,
    db: DBSession,
    redis_client: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    resolved = company_id if current_user.role == UserRole.SUPERADMIN else current_user.company_id
    redis_svc = RedisService(redis_client)
    return await camera_service.stop_pipeline(db, pipeline_id, resolved, redis_svc)
