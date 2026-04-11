from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, ForbiddenException, NotFoundException
from app.models.tenant import Location
from app.models.user import User, UserRole
from app.models.vision import AIModel, Camera
from app.schemas.vision_schema import (
    AIModelCreate,
    AIModelUpdate,
    CameraCreate,
    CameraUpdate,
)


def _resolve_company_id(user: User, requested_company_id: UUID | None) -> UUID:
    if user.role == UserRole.SUPERADMIN:
        if requested_company_id is None:
            raise BadRequestException(detail="company_id is required for superadmin")
        return requested_company_id
    if user.company_id is None:
        raise ForbiddenException(detail="User has no company assigned")
    return user.company_id


# ── Camera CRUD ──

async def create_camera(db: AsyncSession, data: CameraCreate, user: User) -> Camera:
    company_id = _resolve_company_id(user, data.company_id)

    if data.location_id:
        loc_result = await db.execute(
            select(Location).where(
                Location.id == data.location_id,
                Location.company_id == company_id,
            )
        )
        if loc_result.scalar_one_or_none() is None:
            raise BadRequestException(
                detail="Location not found or does not belong to this company"
            )

    camera = Camera(
        company_id=company_id,
        location_id=data.location_id,
        name=data.name,
        stream_url=data.stream_url,
        protocol=data.protocol,
        description=data.description,
    )
    db.add(camera)
    await db.flush()
    await db.refresh(camera)
    return camera


async def get_camera(db: AsyncSession, camera_id: UUID, company_id: UUID) -> Camera:
    result = await db.execute(
        select(Camera).where(Camera.id == camera_id, Camera.company_id == company_id)
    )
    camera = result.scalar_one_or_none()
    if camera is None:
        raise NotFoundException(detail="Camera not found")
    return camera


async def list_cameras(db: AsyncSession, company_id: UUID) -> list[Camera]:
    result = await db.execute(
        select(Camera)
        .where(Camera.company_id == company_id)
        .order_by(Camera.created_at.desc())
    )
    return list(result.scalars().all())


async def update_camera(
    db: AsyncSession, camera_id: UUID, data: CameraUpdate, company_id: UUID
) -> Camera:
    camera = await get_camera(db, camera_id, company_id)
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(camera, field, value)
    await db.flush()
    await db.refresh(camera)
    return camera


async def delete_camera(db: AsyncSession, camera_id: UUID, company_id: UUID) -> None:
    camera = await get_camera(db, camera_id, company_id)
    await db.delete(camera)
    await db.flush()


# ── AI Model CRUD ──

async def create_ai_model(db: AsyncSession, data: AIModelCreate, user: User) -> AIModel:
    company_id = _resolve_company_id(user, data.company_id)
    model = AIModel(
        company_id=company_id,
        name=data.name,
        model_type=data.model_type,
        file_path=data.file_path,
        version=data.version,
        config=data.config,
    )
    db.add(model)
    await db.flush()
    await db.refresh(model)
    return model


async def get_ai_model(db: AsyncSession, model_id: UUID, company_id: UUID) -> AIModel:
    result = await db.execute(
        select(AIModel).where(AIModel.id == model_id, AIModel.company_id == company_id)
    )
    model = result.scalar_one_or_none()
    if model is None:
        raise NotFoundException(detail="AI Model not found")
    return model


async def list_ai_models(db: AsyncSession, company_id: UUID) -> list[AIModel]:
    result = await db.execute(
        select(AIModel)
        .where(AIModel.company_id == company_id)
        .order_by(AIModel.created_at.desc())
    )
    return list(result.scalars().all())


async def update_ai_model(
    db: AsyncSession, model_id: UUID, data: AIModelUpdate, company_id: UUID
) -> AIModel:
    model = await get_ai_model(db, model_id, company_id)
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(model, field, value)
    await db.flush()
    await db.refresh(model)
    return model
