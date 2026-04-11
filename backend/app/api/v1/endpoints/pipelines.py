from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.dependencies import CurrentUser, DBSession, RedisClient, require_role
from app.models.user import User, UserRole
from app.schemas.vision_schema import PipelineCreate, PipelineResponse, PipelineUpdate
from app.services import vision_service
from app.services.redis_service import RedisService

router = APIRouter(prefix="/pipelines", tags=["Pipelines"])


def _resolve(user: User, company_id: UUID | None = None) -> UUID:
    if user.role == UserRole.SUPERADMIN:
        return company_id  # type: ignore[return-value]
    return user.company_id  # type: ignore[return-value]


@router.post("", response_model=PipelineResponse, status_code=201)
async def create_pipeline(
    data: PipelineCreate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
):
    return await vision_service.create_pipeline(db, data, current_user)


@router.get("", response_model=list[PipelineResponse])
async def list_pipelines(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = None,
):
    return await vision_service.list_pipelines(db, _resolve(current_user, company_id))


@router.get("/{pipeline_id}", response_model=PipelineResponse)
async def get_pipeline(
    pipeline_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = None,
):
    return await vision_service.get_pipeline(
        db, pipeline_id, _resolve(current_user, company_id)
    )


@router.put("/{pipeline_id}", response_model=PipelineResponse)
async def update_pipeline(
    pipeline_id: UUID,
    data: PipelineUpdate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    return await vision_service.update_pipeline(
        db, pipeline_id, data, _resolve(current_user, company_id)
    )


@router.post("/{pipeline_id}/start", response_model=PipelineResponse)
async def start_pipeline(
    pipeline_id: UUID,
    db: DBSession,
    redis_client: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    redis_svc = RedisService(redis_client)
    return await vision_service.start_pipeline(
        db, pipeline_id, _resolve(current_user, company_id), redis_svc
    )


@router.post("/{pipeline_id}/stop", response_model=PipelineResponse)
async def stop_pipeline(
    pipeline_id: UUID,
    db: DBSession,
    redis_client: RedisClient,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    redis_svc = RedisService(redis_client)
    return await vision_service.stop_pipeline(
        db, pipeline_id, _resolve(current_user, company_id), redis_svc
    )
