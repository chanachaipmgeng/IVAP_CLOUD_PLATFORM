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
        "integrations:read",
        "integrations:write",
        "integrations:deliveries:read",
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
        "integrations:deliveries:read",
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


async def _role_for_code(db: AsyncSession, company_id: UUID, code: str) -> Role | None:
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


async def primary_assigned_role_code(db: AsyncSession, user: User) -> str:
    """Single role code for JWT/UI when one primary assignment is expected."""
    codes = await get_assigned_role_codes(db, user)
    if codes:
        return sorted(codes)[0]
    return user.role


async def jwt_permission_claims(db: AsyncSession, user: User) -> list[str]:
    """Sorted permission strings embedded in access tokens at login."""
    return sorted(await get_user_permissions(db, user))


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
    if user.company_id and codes:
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


RESERVED_ROLE_CODES = frozenset(
    {UserRole.SUPERADMIN.value, UserRole.COMPANY_ADMIN.value, UserRole.USER.value}
)

KNOWN_PERMISSIONS: tuple[str, ...] = tuple(
    sorted({p for perms in DEFAULT_PERMISSIONS.values() for p in perms if p != "*"})
)


def list_known_permissions() -> list[str]:
    return list(KNOWN_PERMISSIONS)


def _normalize_role_code(code: str) -> str:
    return code.strip().lower().replace(" ", "_")


def _validate_permission_list(permissions: list[str]) -> list[str]:
    cleaned = sorted({p.strip() for p in permissions if p and p.strip()})
    if not cleaned:
        raise ValueError("At least one permission is required")
    unknown = [p for p in cleaned if p not in KNOWN_PERMISSIONS]
    if unknown:
        raise ValueError(f"Unknown permissions: {', '.join(unknown)}")
    return cleaned


async def _get_tenant_role(
    db: AsyncSession, company_id: UUID, role_id: UUID
) -> Role | None:
    result = await db.execute(
        select(Role).where(Role.id == role_id, Role.company_id == company_id)
    )
    return result.scalar_one_or_none()


async def _set_role_permissions(
    db: AsyncSession, role_id: UUID, permissions: list[str]
) -> None:
    await db.execute(delete(RolePermission).where(RolePermission.role_id == role_id))
    for perm in permissions:
        db.add(RolePermission(id=uuid4(), role_id=role_id, permission=perm))
    await db.flush()


async def create_custom_role(
    db: AsyncSession,
    company_id: UUID,
    *,
    code: str,
    name: str,
    permissions: list[str],
    description: str | None = None,
) -> tuple[Role, list[str]]:
    await ensure_system_roles(db, company_id)
    norm_code = _normalize_role_code(code)
    if norm_code in RESERVED_ROLE_CODES:
        raise ValueError("Role code is reserved for system roles")
    if not norm_code or len(norm_code) < 2:
        raise ValueError("Role code must be at least 2 characters")
    perms = _validate_permission_list(permissions)
    existing = await _role_for_code(db, company_id, norm_code)
    if existing is not None:
        raise ValueError("Role code already exists for this tenant")
    role = Role(
        id=uuid4(),
        company_id=company_id,
        code=norm_code,
        name=name.strip(),
        description=(description or "").strip() or None,
        is_system=False,
    )
    db.add(role)
    await db.flush()
    await _set_role_permissions(db, role.id, perms)
    return role, perms


async def update_custom_role(
    db: AsyncSession,
    company_id: UUID,
    role_id: UUID,
    *,
    name: str | None = None,
    description: str | None = None,
    permissions: list[str] | None = None,
) -> tuple[Role, list[str]]:
    role = await _get_tenant_role(db, company_id, role_id)
    if role is None:
        raise LookupError("Role not found")
    if role.is_system:
        raise ValueError("System roles cannot be edited")
    if name is not None:
        role.name = name.strip()
    if description is not None:
        role.description = description.strip() or None
    if permissions is not None:
        perms = _validate_permission_list(permissions)
        await _set_role_permissions(db, role.id, perms)
    else:
        rows = await db.execute(
            select(RolePermission.permission)
            .where(RolePermission.role_id == role.id)
            .order_by(RolePermission.permission)
        )
        perms = [r[0] for r in rows.all()]
    await db.flush()
    return role, perms


async def delete_custom_role(
    db: AsyncSession,
    company_id: UUID,
    role_id: UUID,
) -> None:
    role = await _get_tenant_role(db, company_id, role_id)
    if role is None:
        raise LookupError("Role not found")
    if role.is_system:
        raise ValueError("System roles cannot be deleted")
    assigned = await db.execute(
        select(UserRoleAssignment.id)
        .where(
            UserRoleAssignment.role_id == role_id,
            UserRoleAssignment.company_id == company_id,
        )
        .limit(1)
    )
    if assigned.scalar_one_or_none() is not None:
        raise ValueError("Role is assigned to users; reassign them first")
    await db.execute(delete(RolePermission).where(RolePermission.role_id == role_id))
    await db.delete(role)
    await db.flush()


async def assign_user_to_role_id(
    db: AsyncSession,
    user_id: UUID,
    role_id: UUID,
    company_id: UUID,
) -> User:
    from app.models.user import User as UserModel

    user = (
        await db.execute(select(UserModel).where(UserModel.id == user_id))
    ).scalar_one_or_none()
    if user is None or user.company_id != company_id:
        raise LookupError("User not found")
    role = await _get_tenant_role(db, company_id, role_id)
    if role is None:
        raise LookupError("Role not found")
    await db.execute(
        delete(UserRoleAssignment).where(
            UserRoleAssignment.user_id == user_id,
            UserRoleAssignment.company_id == company_id,
        )
    )
    db.add(
        UserRoleAssignment(
            id=uuid4(),
            user_id=user_id,
            role_id=role.id,
            company_id=company_id,
        )
    )
    if role.code in (UserRole.COMPANY_ADMIN.value, UserRole.USER.value):
        user.role = role.code
    else:
        user.role = UserRole.USER.value
    await db.flush()
    await db.refresh(user)
    return user


async def get_user_assigned_role_id(
    db: AsyncSession, user_id: UUID, company_id: UUID
) -> UUID | None:
    result = await db.execute(
        select(UserRoleAssignment.role_id)
        .where(
            UserRoleAssignment.user_id == user_id,
            UserRoleAssignment.company_id == company_id,
        )
        .limit(1)
    )
    row = result.scalar_one_or_none()
    return row


def _fallback_role_name(code: str) -> str:
    return code.replace("_", " ").title()


async def bulk_assigned_role_display(
    db: AsyncSession,
    users: list[User],
) -> dict[UUID, tuple[str, str]]:
    """Map user id → (role_code, role_name) for list/detail API enrichment."""
    if not users:
        return {}

    result: dict[UUID, tuple[str, str]] = {}
    by_company: dict[UUID, list[User]] = {}

    for user in users:
        if user.company_id is None:
            code = user.role or UserRole.SUPERADMIN.value
            result[user.id] = (code, _fallback_role_name(code))
            continue
        by_company.setdefault(user.company_id, []).append(user)

    for company_id, company_users in by_company.items():
        user_ids = [u.id for u in company_users]
        rows = await db.execute(
            select(UserRoleAssignment.user_id, Role.code, Role.name)
            .join(Role, Role.id == UserRoleAssignment.role_id)
            .where(
                UserRoleAssignment.company_id == company_id,
                UserRoleAssignment.user_id.in_(user_ids),
            )
        )
        assigned = {uid: (code, name) for uid, code, name in rows.all()}

        missing = [u for u in company_users if u.id not in assigned]
        if missing:
            codes = {u.role for u in missing}
            name_rows = await db.execute(
                select(Role.code, Role.name).where(
                    Role.company_id == company_id,
                    Role.code.in_(tuple(codes)),
                )
            )
            code_to_name = {code: name for code, name in name_rows.all()}
            for user in missing:
                code = user.role or UserRole.USER.value
                name = code_to_name.get(code) or _fallback_role_name(code)
                assigned[user.id] = (code, name)

        result.update(assigned)

    return result
