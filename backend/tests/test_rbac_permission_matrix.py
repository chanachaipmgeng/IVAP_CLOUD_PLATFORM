"""RBAC permission matrix — pure + lightly mocked authorization helpers."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.models.user import UserRole
from app.services import rbac_service as rbac


def test_permission_granted_star_exact_and_wildcard():
    assert rbac._permission_granted(frozenset({"*"}), "anything:write") is True
    assert rbac._permission_granted(frozenset({"cameras:read"}), "cameras:read") is True
    assert (
        rbac._permission_granted(frozenset({"cameras:read"}), "cameras:write") is False
    )
    assert rbac._permission_granted(frozenset({"cameras:*"}), "cameras:write") is True
    assert rbac._permission_granted(frozenset({"cameras:*"}), "pipelines:read") is False


def test_rbac_flags_and_known_permissions(monkeypatch):
    monkeypatch.setenv("ENABLE_RBAC_AUTH", "1")
    assert rbac.rbac_auth_enabled() is True
    monkeypatch.setenv("ENABLE_RBAC_AUTH", "0")
    assert rbac.rbac_auth_enabled() is False

    perms = rbac.list_known_permissions()
    assert "cameras:read" in perms
    assert "*" not in perms

    assert rbac._normalize_role_code(" Company Admin ") == "company_admin"
    cleaned = rbac._validate_permission_list([" cameras:read ", "events:read", ""])
    assert cleaned == ["cameras:read", "events:read"]
    with pytest.raises(ValueError, match="At least one"):
        rbac._validate_permission_list(["", "  "])
    with pytest.raises(ValueError, match="Unknown"):
        rbac._validate_permission_list(["cameras:read", "nope:x"])


def test_is_platform_superadmin():
    sa = SimpleNamespace(role=UserRole.SUPERADMIN.value, company_id=None)
    assert rbac.is_platform_superadmin(sa) is True
    tenant = SimpleNamespace(role=UserRole.SUPERADMIN.value, company_id=uuid4())
    assert rbac.is_platform_superadmin(tenant) is False


@pytest.mark.asyncio
async def test_get_assigned_and_effective_role_codes(monkeypatch):
    sa = SimpleNamespace(id=uuid4(), role=UserRole.SUPERADMIN.value, company_id=None)
    db = AsyncMock()
    assert await rbac.get_assigned_role_codes(db, sa) == frozenset(
        {UserRole.SUPERADMIN.value}
    )

    orphan = SimpleNamespace(id=uuid4(), role=UserRole.USER.value, company_id=None)
    assert await rbac.get_assigned_role_codes(db, orphan) == frozenset(
        {UserRole.USER.value}
    )

    user = SimpleNamespace(
        id=uuid4(),
        role=UserRole.COMPANY_ADMIN.value,
        company_id=uuid4(),
    )
    result = MagicMock()
    result.all.return_value = [("user",)]
    db.execute = AsyncMock(return_value=result)
    assigned = await rbac.get_assigned_role_codes(db, user)
    assert assigned == frozenset({"user"})

    monkeypatch.setenv("ENABLE_RBAC_AUTH", "1")
    assert await rbac.get_effective_role_codes(db, user) == frozenset({"user"})

    monkeypatch.setenv("ENABLE_RBAC_AUTH", "0")
    # assigned has user, legacy role company_admin → union
    codes = await rbac.get_effective_role_codes(db, user)
    assert UserRole.COMPANY_ADMIN.value in codes
    assert "user" in codes


@pytest.mark.asyncio
async def test_user_permissions_and_has_permission(monkeypatch):
    sa = SimpleNamespace(id=uuid4(), role=UserRole.SUPERADMIN.value, company_id=None)
    db = AsyncMock()
    assert await rbac.get_user_permissions(db, sa) == frozenset({"*"})
    assert await rbac.user_has_permission(db, sa, "anything") is True
    assert await rbac.user_has_any_permission(db, sa, "a", "b") is True

    user = SimpleNamespace(
        id=uuid4(),
        role=UserRole.USER.value,
        company_id=None,
    )
    monkeypatch.setenv("ENABLE_RBAC_AUTH", "0")
    perms = await rbac.get_user_permissions(db, user)
    assert "events:read" in perms
    assert "cameras:write" not in perms
    assert await rbac.user_has_permission(db, user, "events:read") is True
    assert await rbac.user_has_any_permission(db, user, "cameras:write", "events:read")
    assert not await rbac.user_has_any_permission(db, user, "cameras:write")


@pytest.mark.asyncio
async def test_user_has_any_role(monkeypatch):
    user = SimpleNamespace(id=uuid4(), role=UserRole.USER.value, company_id=None)
    db = AsyncMock()
    monkeypatch.setenv("ENABLE_RBAC_AUTH", "0")
    assert await rbac.user_has_any_role(db, user, UserRole.USER.value) is True
    assert await rbac.user_has_any_role(db, user, UserRole.COMPANY_ADMIN.value) is False


def test_fallback_role_name():
    assert rbac._fallback_role_name("company_admin") == "Company Admin"
