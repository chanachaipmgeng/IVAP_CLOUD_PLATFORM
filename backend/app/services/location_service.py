from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, NotFoundException
from app.models.tenant import Location
from app.models.user import User, UserRole
from app.schemas.vision_schema import LocationCreate, LocationUpdate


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


async def delete_location(
    db: AsyncSession, location_id: UUID, company_id: UUID | None
) -> None:
    location = await get_location(db, location_id, company_id)
    await db.delete(location)
    await db.flush()
