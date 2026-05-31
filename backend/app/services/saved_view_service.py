"""Saved filter presets for list pages."""

from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException
from app.models.governance import SavedView


async def list_saved_views(
    db: AsyncSession,
    company_id: UUID,
    user_id: UUID,
    page_key: str | None = None,
) -> list[SavedView]:
    q = select(SavedView).where(
        SavedView.company_id == company_id,
        or_(SavedView.user_id == user_id, SavedView.is_shared.is_(True)),
    )
    if page_key:
        q = q.where(SavedView.page_key == page_key)
    q = q.order_by(SavedView.name.asc())
    result = await db.execute(q)
    return list(result.scalars().all())


async def create_saved_view(
    db: AsyncSession,
    *,
    company_id: UUID,
    user_id: UUID,
    page_key: str,
    name: str,
    filters: dict,
    is_shared: bool = False,
) -> SavedView:
    row = SavedView(
        id=uuid4(),
        company_id=company_id,
        user_id=user_id,
        page_key=page_key,
        name=name,
        filters=filters or {},
        is_shared=is_shared,
    )
    db.add(row)
    await db.flush()
    return row


async def delete_saved_view(
    db: AsyncSession,
    view_id: UUID,
    company_id: UUID,
    user_id: UUID,
) -> None:
    result = await db.execute(
        select(SavedView).where(
            SavedView.id == view_id,
            SavedView.company_id == company_id,
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise NotFoundException(detail="Saved view not found")
    if row.user_id != user_id and not row.is_shared:
        raise NotFoundException(detail="Saved view not found")
    if row.user_id != user_id:
        raise NotFoundException(detail="Only the owner can delete this view")
    await db.delete(row)
    await db.flush()
