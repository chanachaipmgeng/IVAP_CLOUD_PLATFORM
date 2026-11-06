"""SCIM 2.0 Users subset — create / replace / patch(active) / list / get."""

from __future__ import annotations

import secrets
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    NotFoundException,
)
from app.core.security import hash_password
from app.models.user import User, UserRole
from app.schemas.scim_schema import (
    ScimEmail,
    ScimListResponse,
    ScimMeta,
    ScimPatchRequest,
    ScimUserCreate,
    ScimUserReplace,
    ScimUserResource,
)
from app.services import rbac_service


def _display_name(user: User) -> str:
    return user.full_name or user.email


def _role_from_scim(roles: list[dict[str, Any]] | None) -> str:
    if not roles:
        return UserRole.USER.value
    for entry in roles:
        value = str(entry.get("value") or entry.get("display") or "").strip().lower()
        if value in {UserRole.USER.value, UserRole.COMPANY_ADMIN.value}:
            return value
        if value in {"admin", "administrator"}:
            return UserRole.COMPANY_ADMIN.value
    return UserRole.USER.value


def _full_name_from_create(data: ScimUserCreate) -> str:
    if data.displayName and data.displayName.strip():
        return data.displayName.strip()
    if data.name:
        if data.name.formatted and data.name.formatted.strip():
            return data.name.formatted.strip()
        parts = [data.name.givenName or "", data.name.familyName or ""]
        joined = " ".join(p.strip() for p in parts if p and p.strip())
        if joined:
            return joined
    return str(data.userName).split("@")[0]


def to_scim_user(user: User, *, location: str | None = None) -> ScimUserResource:
    created = user.created_at.isoformat() if getattr(user, "created_at", None) else None
    updated = user.updated_at.isoformat() if getattr(user, "updated_at", None) else None
    return ScimUserResource(
        id=user.id,
        userName=user.email,
        displayName=_display_name(user),
        active=bool(user.is_active),
        emails=[ScimEmail(value=user.email, primary=True)],
        roles=[{"value": str(user.role), "display": str(user.role), "primary": "true"}],
        meta=ScimMeta(
            created=created,
            lastModified=updated,
            location=location,
        ),
    )


async def list_users(
    db: AsyncSession,
    company_id: UUID,
    *,
    filter_expr: str | None = None,
    start_index: int = 1,
    count: int = 50,
) -> ScimListResponse:
    start_index = max(start_index, 1)
    count = max(1, min(count, 200))
    query = select(User).where(User.company_id == company_id)
    if filter_expr:
        # Minimal RFC 7644 filter: userName eq "a@b.com" | emails.value eq "…"
        lowered = filter_expr.strip()
        for attr in ("userName", "emails.value"):
            needle = f'{attr} eq "'
            if needle in lowered:
                start = lowered.index(needle) + len(needle)
                end = lowered.find('"', start)
                if end > start:
                    email = lowered[start:end].strip().lower()
                    query = query.where(func.lower(User.email) == email)
                break
            needle_sq = f"{attr} eq '"
            if needle_sq in lowered:
                start = lowered.index(needle_sq) + len(needle_sq)
                end = lowered.find("'", start)
                if end > start:
                    email = lowered[start:end].strip().lower()
                    query = query.where(func.lower(User.email) == email)
                break

    total_q = select(func.count()).select_from(query.subquery())
    total = int((await db.execute(total_q)).scalar_one())
    result = await db.execute(
        query.order_by(User.created_at).offset(start_index - 1).limit(count)
    )
    users = list(result.scalars().all())
    resources = [to_scim_user(u) for u in users]
    return ScimListResponse(
        totalResults=total,
        startIndex=start_index,
        itemsPerPage=len(resources),
        Resources=resources,
    )


async def get_user(
    db: AsyncSession, company_id: UUID, user_id: UUID
) -> ScimUserResource:
    result = await db.execute(
        select(User).where(User.id == user_id, User.company_id == company_id)
    )
    user = result.scalar_one_or_none()
    if user is None:
        raise NotFoundException(detail="User not found")
    return to_scim_user(user)


async def create_user(
    db: AsyncSession, company_id: UUID, data: ScimUserCreate
) -> ScimUserResource:
    email = str(data.userName).strip().lower()
    existing = await db.execute(
        select(User).where(User.email == email, User.company_id == company_id)
    )
    if existing.scalar_one_or_none():
        raise ConflictException(detail="User already exists")

    role = _role_from_scim(data.roles)
    user = User(
        email=email,
        hashed_password=hash_password(secrets.token_urlsafe(32)),
        full_name=_full_name_from_create(data),
        role=role,
        company_id=company_id,
        is_active=bool(data.active),
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    await rbac_service.set_user_primary_role(db, user)
    return to_scim_user(user)


async def replace_user(
    db: AsyncSession,
    company_id: UUID,
    user_id: UUID,
    data: ScimUserReplace,
) -> ScimUserResource:
    result = await db.execute(
        select(User).where(User.id == user_id, User.company_id == company_id)
    )
    user = result.scalar_one_or_none()
    if user is None:
        raise NotFoundException(detail="User not found")

    if data.userName is not None:
        new_email = str(data.userName).strip().lower()
        if new_email != user.email:
            clash = await db.execute(
                select(User).where(
                    User.email == new_email,
                    User.company_id == company_id,
                    User.id != user.id,
                )
            )
            if clash.scalar_one_or_none():
                raise ConflictException(detail="Email already in use")
            user.email = new_email

    if data.displayName is not None and data.displayName.strip():
        user.full_name = data.displayName.strip()
    elif data.name and data.name.formatted:
        user.full_name = data.name.formatted.strip()

    if data.active is not None:
        user.is_active = bool(data.active)

    if data.roles is not None:
        role = _role_from_scim(data.roles)
        user.role = role
        await rbac_service.set_user_primary_role(db, user)

    await db.flush()
    await db.refresh(user)
    return to_scim_user(user)


async def patch_user(
    db: AsyncSession,
    company_id: UUID,
    user_id: UUID,
    data: ScimPatchRequest,
) -> ScimUserResource:
    result = await db.execute(
        select(User).where(User.id == user_id, User.company_id == company_id)
    )
    user = result.scalar_one_or_none()
    if user is None:
        raise NotFoundException(detail="User not found")

    for op in data.Operations:
        op_name = (op.op or "").strip().lower()
        path = (op.path or "").strip()
        if op_name in {"replace", "add"} and (
            path.lower() == "active" or (path == "" and isinstance(op.value, dict))
        ):
            if path.lower() == "active":
                user.is_active = bool(op.value)
            elif isinstance(op.value, dict) and "active" in op.value:
                user.is_active = bool(op.value["active"])
            elif isinstance(op.value, dict) and "displayName" in op.value:
                user.full_name = str(op.value["displayName"]).strip()
            else:
                raise BadRequestException(detail=f"Unsupported patch path: {path}")
        elif op_name == "replace" and path.lower() == "displayname":
            user.full_name = str(op.value).strip()
        else:
            raise BadRequestException(
                detail=f"Unsupported SCIM patch op={op.op!r} path={path!r}"
            )

    await db.flush()
    await db.refresh(user)
    return to_scim_user(user)


async def find_by_username(
    db: AsyncSession, company_id: UUID, user_name: str
) -> User | None:
    result = await db.execute(
        select(User).where(
            User.company_id == company_id,
            or_(
                func.lower(User.email) == user_name.strip().lower(),
            ),
        )
    )
    return result.scalar_one_or_none()
