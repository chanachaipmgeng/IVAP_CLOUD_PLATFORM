from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.dependencies import CurrentUser, DBSession, require_role
from app.models.user import User, UserRole
from app.schemas.vision_schema import LocationCreate, LocationResponse, LocationUpdate
from app.services import location_service

router = APIRouter(prefix="/locations", tags=["Locations"])


def _get_company_id(user: User) -> UUID:
    return user.company_id  # type: ignore[return-value]


@router.get("", response_model=list[LocationResponse])
async def list_locations(
    db: DBSession,
    current_user: CurrentUser,
):
    return await location_service.list_locations(db, _get_company_id(current_user))


@router.post("", response_model=LocationResponse, status_code=201)
async def create_location(
    data: LocationCreate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
):
    return await location_service.create_location(db, data, current_user)


@router.get("/{location_id}", response_model=LocationResponse)
async def get_location(
    location_id: UUID,
    db: DBSession,
    current_user: CurrentUser,
):
    return await location_service.get_location(
        db, location_id, _get_company_id(current_user)
    )


@router.put("/{location_id}", response_model=LocationResponse)
async def update_location(
    location_id: UUID,
    data: LocationUpdate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
):
    return await location_service.update_location(
        db, location_id, data, _get_company_id(current_user)
    )


@router.delete("/{location_id}", status_code=204)
async def delete_location(
    location_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
):
    await location_service.delete_location(
        db, location_id, _get_company_id(current_user)
    )
