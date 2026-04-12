from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile

from app.core.dependencies import CurrentUser, DBSession, require_role
from app.models.user import User, UserRole
from app.schemas.vision_schema import LocationCreate, LocationResponse, LocationUpdate
from app.services import location_service

router = APIRouter(prefix="/locations", tags=["Locations"])


def _resolve(user: User, company_id: UUID | None = None) -> UUID | None:
    if user.role == UserRole.SUPERADMIN:
        return company_id
    return user.company_id  # type: ignore[return-value]


@router.get("", response_model=list[LocationResponse])
async def list_locations(
    db: DBSession,
    current_user: CurrentUser,
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    return await location_service.list_locations(db, resolved)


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
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    return await location_service.get_location(db, location_id, resolved)


@router.post("/{location_id}/floor-plan", response_model=LocationResponse)
async def upload_location_floor_plan(
    location_id: UUID,
    db: DBSession,
    file: UploadFile = File(...),
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = Query(default=None),
):
    """Upload a floor-plan image for E-Map (stored under ``/floor-plans``)."""
    resolved = _resolve(current_user, company_id)
    content = await file.read()
    return await location_service.upload_floor_plan(
        db, location_id, resolved, content, file.filename or "plan.jpg"
    )


@router.put("/{location_id}", response_model=LocationResponse)
async def update_location(
    location_id: UUID,
    data: LocationUpdate,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    return await location_service.update_location(db, location_id, data, resolved)


@router.delete("/{location_id}", status_code=204)
async def delete_location(
    location_id: UUID,
    db: DBSession,
    current_user: User = Depends(require_role("superadmin", "company_admin")),
    company_id: UUID | None = Query(default=None),
):
    resolved = _resolve(current_user, company_id)
    await location_service.delete_location(db, location_id, resolved)
