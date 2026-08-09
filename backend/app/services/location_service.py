import os
import uuid as uuid_mod
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, ForbiddenException, NotFoundException
from app.models.tenant import Location
from app.models.user import User, UserRole
from app.schemas.vision_schema import LocationCreate, LocationUpdate
from app.utils.runtime_paths import resolve_writable_dir


def _resolve_company_id(user: User) -> UUID:
    if user.role == UserRole.SUPERADMIN:
        raise ForbiddenException(
            detail="Superadmin must operate through company-specific endpoints"
        )
    if user.company_id is None:
        raise ForbiddenException(detail="User has no company assigned")
    return user.company_id


async def create_location(
    db: AsyncSession, data: LocationCreate, user: User
) -> Location:
    company_id = data.company_id
    if user.role != UserRole.SUPERADMIN and user.company_id != company_id:
        raise ForbiddenException(detail="Cannot create location for another company")

    location = Location(
        company_id=company_id,
        name=data.name,
        address=data.address,
        latitude=data.latitude,
        longitude=data.longitude,
    )
    db.add(location)
    await db.flush()
    await db.refresh(location)
    return location


async def get_location(
    db: AsyncSession, location_id: UUID, company_id: UUID | None
) -> Location:
    stmt = select(Location).where(Location.id == location_id)
    if company_id is not None:
        stmt = stmt.where(Location.company_id == company_id)
    result = await db.execute(stmt)
    location = result.scalar_one_or_none()
    if location is None:
        raise NotFoundException(detail="Location not found")
    return location


async def list_locations(db: AsyncSession, company_id: UUID | None) -> list[Location]:
    stmt = select(Location)
    if company_id is not None:
        stmt = stmt.where(Location.company_id == company_id)
    stmt = stmt.order_by(Location.created_at.desc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def update_location(
    db: AsyncSession,
    location_id: UUID,
    data: LocationUpdate,
    company_id: UUID | None,
) -> Location:
    location = await get_location(db, location_id, company_id)
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(location, field, value)
    await db.flush()
    await db.refresh(location)
    return location


def _floor_plan_dir() -> str:
    return resolve_writable_dir("FLOOR_PLAN_DIR")


async def upload_floor_plan(
    db: AsyncSession,
    location_id: UUID,
    company_id: UUID | None,
    file_content: bytes,
    original_filename: str,
) -> Location:
    """Save image to disk and set ``map_image_url`` (path under ``/floor-plans``)."""
    location = await get_location(db, location_id, company_id)
    if company_id is not None and location.company_id != company_id:
        raise ForbiddenException(detail="Location does not belong to your company")

    ext = os.path.splitext(original_filename or "")[1].lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
        raise BadRequestException(detail="Floor plan must be an image (jpg, png, webp, gif)")
    if len(file_content) > 15 * 1024 * 1024:
        raise BadRequestException(detail="File too large (max 15MB)")

    floor_plan_dir = _floor_plan_dir()
    os.makedirs(floor_plan_dir, exist_ok=True)
    fname = f"{location_id}_{uuid_mod.uuid4().hex[:10]}{ext or '.jpg'}"
    fpath = os.path.join(floor_plan_dir, fname)
    with open(fpath, "wb") as f:
        f.write(file_content)

    location.map_image_url = f"/floor-plans/{fname}"
    await db.flush()
    await db.refresh(location)
    return location


async def delete_location(
    db: AsyncSession, location_id: UUID, company_id: UUID | None
) -> None:
    location = await get_location(db, location_id, company_id)
    await db.delete(location)
    await db.flush()
