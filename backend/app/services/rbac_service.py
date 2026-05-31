"""Enterprise RBAC — role seeding, assignments, and authorization helpers."""

from __future__ import annotations

import os
from uuid import UUID, uuid4

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.governance import Role, RolePermission, UserRoleAssignment
from app.models.tenant import Company
from app.models.user import User, UserRole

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
        "models:read",
        "models:write",
        "ai_studio:read",
        "ai_studio:write",
    ],
    "user": [
        "cameras:read",
        "pipelines:read",
        "events:read",
        "settings:read",
        "ai_studio:read",
    ],
}

# Map legacy ``require_role(...)`` tuples to permission checks (strict RBAC mode).
ROLE_TO_PERMISSIONS: dict[str, frozenset[str]] = {
    UserRole.SUPERADMIN.value: frozenset({"*"}),
    UserRole.COMPANY_ADMIN.value: frozenset(DEFAULT_PERMISSIONS["company_admin"]),
    UserRole.USER.value: frozenset(DEFAULT_PERMISSIONS["user"]),
}


def rbac_auth_enabled() -> bool:
    """When ON, endpoint auth reads ``user_role_assignments`` (no legacy fallback)."""
    return os.environ.get("ENABLE_RBAC_AUTH", "1") not in ("0", "false", "")


def is_platform_superadmin(user: User) -> bool:
    return user.role == UserRole.SUPERADMIN.value and user.company_id is None


async def ensure_system_roles(db: AsyncSession, company_id: UUID) -> None:
    """Create tenant-scoped system roles mirroring legacy ``User.role`` values."""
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


async def _role_for_code(
    db: AsyncSession, company_id: UUID, code: str
) -> Role | None:
    result = await db.execute(
        select(Role).where(Role.company_id == company_id, Role.code == code)
    )
    return result.scalar_one_or_none()


async def sync_user_role_assignment(
    db: AsyncSession,
    user: User,
) -> None:
    """Ensure ``user_role_assignments`` reflects the user's legacy ``User.role``."""
    if not user.company_id:
        return
    await ensure_system_roles(db, user.company_id)
    role = await _role_for_code(db, user.company_id, user.role)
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


async def set_user_primary_role(
    db: AsyncSession,
    user: User,
    role_code: str | None = None,
) -> None:
    """Replace tenant role assignments with a single primary role."""
    if not user.company_id:
        return
    code = (role_code or user.role or UserRole.USER.value).strip()
    await ensure_system_roles(db, user.company_id)
    role = await _role_for_code(db, user.company_id, code)
    if role is None:
        return
    await db.execute(
        delete(UserRoleAssignment).where(
            UserRoleAssignment.user_id == user.id,
            UserRoleAssignment.company_id == user.company_id,
        )
    )
    db.add(
        UserRoleAssignment(
            id=uuid4(),
            user_id=user.id,
            role_id=role.id,
            company_id=user.company_id,
        )
    )
    await db.flush()


async def get_assigned_role_codes(db: AsyncSession, user: User) -> frozenset[str]:
    if is_platform_superadmin(user):
        return frozenset({UserRole.SUPERADMIN.value})
    if user.company_id is None:
        return frozenset({user.role})
    result = await db.execute(
        select(Role.code)
        .join(UserRoleAssignment, UserRoleAssignment.role_id == Role.id)
        .where(
            UserRoleAssignment.user_id == user.id,
            UserRoleAssignment.company_id == user.company_id,
        )
    )
    return frozenset(r[0] for r in result.all())


async def get_effective_role_codes(db: AsyncSession, user: User) -> frozenset[str]:
    """Role codes used by ``require_role`` — RBAC assignments with legacy fallback."""
    assigned = await get_assigned_role_codes(db, user)
    if assigned:
        if rbac_auth_enabled():
            return assigned
        if user.role in assigned:
            return assigned
        return assigned | frozenset({user.role})
    if rbac_auth_enabled():
        await sync_user_role_assignment(db, user)
        assigned = await get_assigned_role_codes(db, user)
        if assigned:
            return assigned
    return frozenset({user.role})


async def get_user_permissions(db: AsyncSession, user: User) -> frozenset[str]:
    if is_platform_superadmin(user):
        return frozenset({"*"})
    codes = await get_effective_role_codes(db, user)
    perms: set[str] = set()
    for code in codes:
        perms.update(DEFAULT_PERMISSIONS.get(code, ()))
        perms.update(ROLE_TO_PERMISSIONS.get(code, ()))
    if not perms and user.company_id:
        role_ids = await db.execute(
            select(Role.id).where(
                Role.company_id == user.company_id,
                Role.code.in_(tuple(codes)),
            )
        )
        for (rid,) in role_ids.all():
            rows = await db.execute(
                select(RolePermission.permission).where(RolePermission.role_id == rid)
            )
            perms.update(r[0] for r in rows.all())
    return frozenset(perms)


def _permission_granted(have: frozenset[str], need: str) -> bool:
    if "*" in have:
        return True
    if need in have:
        return True
    need_prefix = need.split(":", 1)[0] + ":"
    return any(p.endswith(":*") and need.startswith(p[:-1]) for p in have)


async def user_has_any_role(
    db: AsyncSession,
    user: User,
    *allowed_roles: str,
) -> bool:
    effective = await get_effective_role_codes(db, user)
    return bool(effective.intersection(allowed_roles))


async def user_has_permission(db: AsyncSession, user: User, permission: str) -> bool:
    perms = await get_user_permissions(db, user)
    return _permission_granted(perms, permission)


async def user_has_any_permission(
    db: AsyncSession,
    user: User,
    *permissions: str,
) -> bool:
    perms = await get_user_permissions(db, user)
    return any(_permission_granted(perms, p) for p in permissions)


async def backfill_company_rbac(db: AsyncSession, company_id: UUID) -> int:
    """Seed roles + sync assignments for every user in a tenant."""
    await ensure_system_roles(db, company_id)
    result = await db.execute(select(User).where(User.company_id == company_id))
    users = list(result.scalars().all())
    for user in users:
        await set_user_primary_role(db, user)
    return len(users)


async def backfill_all_rbac(db: AsyncSession) -> tuple[int, int]:
    """Seed RBAC for all companies. Returns (company_count, user_count)."""
    companies = list((await db.execute(select(Company.id))).scalars().all())
    user_total = 0
    for company_id in companies:
        user_total += await backfill_company_rbac(db, company_id)
    return len(companies), user_total


async def list_tenant_roles_with_permissions(
    db: AsyncSession,
    company_id: UUID,
) -> list[tuple[Role, list[str]]]:
    """Return tenant roles ordered by code with permission strings."""
    await ensure_system_roles(db, company_id)
    result = await db.execute(
        select(Role).where(Role.company_id == company_id).order_by(Role.code)
    )
    roles = list(result.scalars().all())
    out: list[tuple[Role, list[str]]] = []
    for role in roles:
        rows = await db.execute(
            select(RolePermission.permission)
            .where(RolePermission.role_id == role.id)
            .order_by(RolePermission.permission)
        )
        out.append((role, [r[0] for r in rows.all()]))
    return out


async def build_rbac_me_payload(db: AsyncSession, user: User) -> dict:
    roles = sorted(await get_effective_role_codes(db, user))
    perms = sorted(await get_user_permissions(db, user))
    return {
        "roles": roles,
        "permissions": perms,
        "rbac_strict": rbac_auth_enabled(),
    }
