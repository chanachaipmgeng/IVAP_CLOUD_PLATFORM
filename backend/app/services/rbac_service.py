"""RBAC role seeding and assignment helpers."""

from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.governance import Role, RolePermission, UserRoleAssignment
from app.models.user import User

DEFAULT_PERMISSIONS: dict[str, list[str]] = {
    "superadmin": ["*"],
    "company_admin": [
        "cameras:read",
        "cameras:write",
        "pipelines:read",
        "pipelines:write",
        "events:read",
        "events:write",
        "users:read",
        "users:write",
        "settings:read",
        "settings:write",
    ],
    "user": [
        "cameras:read",
        "pipelines:read",
        "events:read",
        "settings:read",
    ],
}


async def ensure_system_roles(db: AsyncSession, company_id: UUID) -> None:
    """Create tenant-scoped system roles mirroring legacy User.role values."""
    for code, perms in DEFAULT_PERMISSIONS.items():
        if code == "superadmin":
            continue
        result = await db.execute(
            select(Role).where(Role.company_id == company_id, Role.code == code)
        )
        role = result.scalar_one_or_none()
        if role is None:
            role = Role(
                id=uuid4(),
                company_id=company_id,
                code=code,
                name=code.replace("_", " ").title(),
                is_system=True,
            )
            db.add(role)
            await db.flush()
        existing = await db.execute(
            select(RolePermission.permission).where(RolePermission.role_id == role.id)
        )
        have = {r[0] for r in existing.all()}
        for p in perms:
            if p not in have:
                db.add(RolePermission(id=uuid4(), role_id=role.id, permission=p))
        await db.flush()


async def sync_user_role_assignment(
    db: AsyncSession,
    user: User,
) -> None:
    """Ensure user_role_assignments row exists for the user's legacy role."""
    if not user.company_id:
        return
    await ensure_system_roles(db, user.company_id)
    result = await db.execute(
        select(Role).where(
            Role.company_id == user.company_id,
            Role.code == user.role,
        )
    )
    role = result.scalar_one_or_none()
    if role is None:
        return
    existing = await db.execute(
        select(UserRoleAssignment).where(
            UserRoleAssignment.user_id == user.id,
            UserRoleAssignment.role_id == role.id,
            UserRoleAssignment.company_id == user.company_id,
        )
    )
    if existing.scalar_one_or_none() is None:
        db.add(
            UserRoleAssignment(
                id=uuid4(),
                user_id=user.id,
                role_id=role.id,
                company_id=user.company_id,
            )
        )
        await db.flush()
