from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.dependencies import CurrentUser, DBSession, require_role
from app.models.user import User, UserRole
from app.schemas.vision_schema import (
    CameraCreate,
    CameraResponse,
    CameraUpdate,
)
from app.services import camera_service

router = APIRouter(prefix="/cameras", tags=["Cameras"])


def _resolve(user: User, company_id: UUID | None = None) -> UUID:
    if user.role == UserRole.SUPERADMIN:
        return company_id  # type: ignore[return-value]
    return user.company_id  # type: ignore[return-value]


@router.post("", response_model=CameraResponse, status_code=201)
async def create_camera(
    data: CameraCreate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
):
    return await camera_service.create_camera(db, data, current_user)


@router.get("", response_model=list[CameraResponse])
async def list_cameras(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = None,
):
    return await camera_service.list_cameras(db, _resolve(current_user, company_id))


@router.get("/{camera_id}", response_model=CameraResponse)
async def get_camera(
    camera_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = None,
):
    return await camera_service.get_camera(
        db, camera_id, _resolve(current_user, company_id)
    )


@router.put("/{camera_id}", response_model=CameraResponse)
async def update_camera(
    camera_id: UUID,
    data: CameraUpdate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    return await camera_service.update_camera(
        db, camera_id, data, _resolve(current_user, company_id)
    )


@router.delete("/{camera_id}", status_code=204)
async def delete_camera(
    camera_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = None,
):
    await camera_service.delete_camera(
        db, camera_id, _resolve(current_user, company_id)
    )
