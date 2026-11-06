"""Targeted coverage for app.services.user_service."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.core.exceptions import (
    ConflictException,
    ForbiddenException,
    UnauthorizedException,
)
from app.core.security import hash_password, verify_password
from app.models.tenant import Company
from app.models.user import User, UserRole
from app.schemas.user_schema import (
    UserCreate,
    UserEmployeeProfile,
    UserUpdate,
)
from app.services import user_service as us


def _load_test_session_local():
    try:
        from tests.conftest import TestSessionLocal as _T
    except ImportError:  # pragma: no cover
        import importlib.util
        from pathlib import Path

        path = Path(__file__).resolve().parent / "conftest.py"
        spec = importlib.util.spec_from_file_location("_ivap_conftest", path)
        mod = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(mod)
        _T = mod.TestSessionLocal
    return _T


TestSessionLocal = _load_test_session_local()


def test_merge_employee_profile_model_and_dict():
    u = User(
        id=uuid4(),
        email="e@x.com",
        hashed_password="x",
        full_name="F",
        role=UserRole.USER.value,
        company_id=None,
        ui_preferences={"other": 1},
    )
    prof = UserEmployeeProfile(phone="081", department="")
    us._merge_employee_profile(u, prof)
    assert u.ui_preferences["employee_profile"]["phone"] == "081"
    assert u.ui_preferences["employee_profile"]["department"] is None
    us._merge_employee_profile(u, {"job_title": " Dev "})
    assert u.ui_preferences["employee_profile"]["job_title"] == " Dev "


def test_apply_profile_on_create():
    u = User(
        id=uuid4(),
        email="e2@x.com",
        hashed_password="x",
        full_name="F2",
        role=UserRole.USER.value,
        company_id=None,
    )
    us._apply_profile_on_create(u, None)
    assert u.ui_preferences is None
    us._apply_profile_on_create(u, UserEmployeeProfile(notes="n"))
    assert u.ui_preferences["employee_profile"]["notes"] == "n"


@pytest.mark.asyncio
async def test_create_user_forbidden_superadmin_without_platform():
    uc = UserCreate(
        email="nsa@x.com",
        password="UniquePass99!",
        full_name="N",
        role=UserRole.SUPERADMIN.value,
    )
    async with TestSessionLocal() as db:
        tenant = User(
            id=uuid4(),
            email="tenant@x.com",
            hashed_password="x",
            full_name="T",
            role=UserRole.COMPANY_ADMIN.value,
            company_id=uuid4(),
        )
        with pytest.raises(ForbiddenException):
            await us.create_user(db, uc, current_user=tenant)


@pytest.mark.asyncio
async def test_create_user_conflict_duplicate_email():
    async with TestSessionLocal() as db:
        co = Company(
            id=uuid4(),
            name="UCo",
            slug=f"uco-{uuid4().hex[:8]}",
            description="d",
        )
        db.add(co)
        await db.flush()
        existing = User(
            id=uuid4(),
            email="dup@x.com",
            hashed_password=hash_password("UniquePass99!"),
            full_name="E",
            role=UserRole.USER.value,
            company_id=co.id,
        )
        db.add(existing)
        await db.commit()
        co_id = co.id

    uc = UserCreate(
        email="dup@x.com",
        password="OtherPass88!",
        full_name="N",
        role=UserRole.USER.value,
        company_id=co_id,
    )
    sa = User(
        id=uuid4(),
        email="sa@x.com",
        hashed_password="x",
        full_name="SA",
        role=UserRole.SUPERADMIN.value,
        company_id=None,
    )
    async with TestSessionLocal() as db:
        with pytest.raises(ConflictException):
            await us.create_user(db, uc, current_user=sa)


@pytest.mark.asyncio
async def test_authenticate_user_success_and_fail(monkeypatch):
    pwd = "UniqueLogin77!"
    async with TestSessionLocal() as db:
        co = Company(
            id=uuid4(),
            name="ACo",
            slug=f"aco-{uuid4().hex[:8]}",
            description="d",
        )
        db.add(co)
        await db.flush()
        u = User(
            id=uuid4(),
            email="authuser@test.com",
            hashed_password=hash_password(pwd),
            full_name="Auth",
            role=UserRole.USER.value,
            company_id=co.id,
        )
        db.add(u)
        await db.commit()

    monkeypatch.setattr(us.rbac_service, "sync_user_role_assignment", AsyncMock())
    monkeypatch.setattr(
        us.rbac_service, "primary_assigned_role_code", AsyncMock(return_value="user")
    )
    monkeypatch.setattr(
        us.rbac_service, "jwt_permission_claims", AsyncMock(return_value=[])
    )
    monkeypatch.setattr(us, "mfa_enrollment_pending", AsyncMock(return_value=False))

    async with TestSessionLocal() as db:
        tok = await us.authenticate_user(db, "authuser@test.com", pwd)
        assert tok.access_token

        with pytest.raises(UnauthorizedException):
            await us.authenticate_user(db, "authuser@test.com", "wrong-pass-here")


@pytest.mark.asyncio
async def test_get_user_by_id_and_update_soft_delete_change_password(monkeypatch):
    monkeypatch.setattr(
        us.rbac_service, "user_has_any_role", AsyncMock(return_value=False)
    )
    monkeypatch.setattr(us.current_user_cache, "invalidate_cached_user", AsyncMock())

    async with TestSessionLocal() as db:
        co = Company(
            id=uuid4(),
            name="B",
            slug=f"b-{uuid4().hex[:8]}",
            description="",
        )
        db.add(co)
        await db.flush()
        target = User(
            id=uuid4(),
            email="tgt@x.com",
            hashed_password=hash_password("OldUnique88!"),
            full_name="T",
            role=UserRole.USER.value,
            company_id=co.id,
        )
        actor = User(
            id=uuid4(),
            email="act@x.com",
            hashed_password=hash_password("Actor88!!"),
            full_name="A",
            role=UserRole.SUPERADMIN.value,
            company_id=None,
        )
        db.add(target)
        db.add(actor)
        await db.commit()
        tid = target.id

    async with TestSessionLocal() as db:
        got = await us.get_user_by_id(db, tid)
        assert got.email == "tgt@x.com"

        upd = UserUpdate(
            full_name="New Name", employee_profile=UserEmployeeProfile(phone="099")
        )
        await us.update_user(db, tid, upd, current_user=actor)

        await us.change_password(db, tid, "OldUnique88!", "BrandNew99!")
        await db.commit()

    async with TestSessionLocal() as db:
        row = await us.get_user_by_id(db, tid)
        assert verify_password("BrandNew99!", row.hashed_password)

    async with TestSessionLocal() as db:
        actor2 = await us.get_user_by_id(db, actor.id)
        victim = await us.soft_delete_user(db, tid, current_user=actor2)
        assert victim.is_active is False


@pytest.mark.asyncio
async def test_enrich_user_response_single_and_list(monkeypatch):
    monkeypatch.setattr(
        us.rbac_service,
        "bulk_assigned_role_display",
        AsyncMock(return_value={}),
    )
    async with TestSessionLocal() as db:
        co = Company(
            id=uuid4(),
            name="EnCo",
            slug=f"enc-{uuid4().hex[:8]}",
            description="",
        )
        db.add(co)
        await db.flush()
        u = User(
            id=uuid4(),
            email="en@x.com",
            hashed_password=hash_password("Z"),
            full_name="E",
            role=UserRole.USER.value,
            company_id=co.id,
        )
        db.add(u)
        await db.commit()
        await db.refresh(u)

        r1 = await us.enrich_user_response(db, u)
        assert r1.email == "en@x.com"
        rlist = await us.enrich_user_responses(db, [u])
        assert len(rlist) == 1


@pytest.mark.asyncio
async def test_upload_and_delete_user_avatar(monkeypatch):
    store = MagicMock()
    store.save = MagicMock(return_value="/user_avatars/x.png")

    monkeypatch.setattr(us, "get_media_storage", lambda: store)
    monkeypatch.setattr(us, "delete_stored_media", MagicMock())
    monkeypatch.setattr(
        us.rbac_service, "user_has_any_role", AsyncMock(return_value=False)
    )
    monkeypatch.setattr(us.current_user_cache, "invalidate_cached_user", AsyncMock())

    async with TestSessionLocal() as db:
        co = Company(
            id=uuid4(),
            name="Av",
            slug=f"av-{uuid4().hex[:8]}",
            description="",
        )
        db.add(co)
        await db.flush()
        u = User(
            id=uuid4(),
            email="av@x.com",
            hashed_password=hash_password("X"),
            full_name="Av",
            role=UserRole.USER.value,
            company_id=co.id,
            ui_preferences={"avatar_url": "/old.png"},
        )
        db.add(u)
        await db.commit()
        uid = u.id

    actor = User(
        id=uuid4(),
        email="super@x.com",
        hashed_password="x",
        full_name="S",
        role=UserRole.SUPERADMIN.value,
        company_id=None,
    )

    async with TestSessionLocal() as db:
        await us.upload_user_avatar(
            db,
            uid,
            b"bytes",
            "face.PNG",
            current_user=actor,
        )
        await us.delete_user_avatar(db, uid, current_user=actor)


@pytest.mark.asyncio
async def test_mfa_enrollment_required_superadmin_short_circuit(monkeypatch):
    import app.services.mfa_policy_service as mfa_pol

    user = User(
        id=uuid4(),
        email="m@x.com",
        hashed_password="x",
        full_name="M",
        role=UserRole.SUPERADMIN.value,
        company_id=None,
    )
    monkeypatch.setattr(mfa_pol, "platform_required_roles", lambda: set())
    async with TestSessionLocal() as db:
        assert await us.mfa_enrollment_required(db, user) is False


@pytest.mark.asyncio
async def test_mfa_enrollment_pending_false_when_enabled():
    u = User(
        id=uuid4(),
        email="m2@x.com",
        hashed_password="x",
        full_name="M",
        role=UserRole.USER.value,
        company_id=uuid4(),
        mfa_enabled=True,
    )
    async with TestSessionLocal() as db:
        assert await us.mfa_enrollment_pending(db, u) is False
