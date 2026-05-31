"""RBAC authorization — effective roles, require_role integration, backfill."""

from __future__ import annotations

from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.governance import Role, UserRoleAssignment
from app.models.tenant import Company
from app.models.user import User, UserRole
from app.services import rbac_service
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_backfill_creates_role_assignments(
    db_session: AsyncSession,
    test_company: Company,
    company_admin_user: User,
):
    await rbac_service.ensure_system_roles(db_session, test_company.id)
    count = await rbac_service.backfill_company_rbac(db_session, test_company.id)
    assert count >= 1
    codes = await rbac_service.get_assigned_role_codes(db_session, company_admin_user)
    assert UserRole.COMPANY_ADMIN.value in codes


@pytest.mark.asyncio
async def test_rbac_assignment_overrides_legacy_role_for_auth(
    db_session: AsyncSession,
    test_company: Company,
    normal_user: User,
):
    """User.role=user but RBAC assignment=company_admin → require_role passes."""
    await rbac_service.ensure_system_roles(db_session, test_company.id)
    admin_role = (
        await db_session.execute(
            select(Role).where(
                Role.company_id == test_company.id,
                Role.code == UserRole.COMPANY_ADMIN.value,
            )
        )
    ).scalar_one()

    await db_session.execute(
        delete(UserRoleAssignment).where(
            UserRoleAssignment.user_id == normal_user.id,
            UserRoleAssignment.company_id == test_company.id,
        )
    )
    db_session.add(
        UserRoleAssignment(
            id=uuid4(),
            user_id=normal_user.id,
            role_id=admin_role.id,
            company_id=test_company.id,
        )
    )
    await db_session.flush()

    assert normal_user.role == UserRole.USER.value
    effective = await rbac_service.get_effective_role_codes(db_session, normal_user)
    assert UserRole.COMPANY_ADMIN.value in effective
    assert await rbac_service.user_has_any_role(
        db_session,
        normal_user,
        UserRole.COMPANY_ADMIN.value,
    )


@pytest.mark.asyncio
async def test_company_admin_endpoint_uses_rbac_assignments(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    normal_user: User,
):
    await rbac_service.set_user_primary_role(
        db_session, normal_user, UserRole.COMPANY_ADMIN.value
    )
    normal_user.role = UserRole.USER.value
    await db_session.commit()

    headers = get_auth_headers(normal_user)
    resp = await client.get("/api/v1/settings", headers=headers)
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_login_syncs_rbac_assignment(
    client: AsyncClient,
    db_session: AsyncSession,
    company_admin_user: User,
):
    await db_session.execute(
        delete(UserRoleAssignment).where(
            UserRoleAssignment.user_id == company_admin_user.id
        )
    )
    await db_session.commit()

    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": company_admin_user.email, "password": "password123"},
    )
    assert resp.status_code == 200

    codes = await rbac_service.get_assigned_role_codes(db_session, company_admin_user)
    assert UserRole.COMPANY_ADMIN.value in codes


@pytest.mark.asyncio
async def test_rbac_me_endpoint(
    client: AsyncClient,
    company_admin_user: User,
):
    headers = get_auth_headers(company_admin_user)
    resp = await client.get("/api/v1/enterprise/rbac/me", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert UserRole.COMPANY_ADMIN.value in body["roles"]
    assert "cameras:write" in body["permissions"]
    assert body["rbac_strict"] is True


@pytest.mark.asyncio
async def test_list_tenant_rbac_roles(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    company_admin_user: User,
):
    await rbac_service.ensure_system_roles(db_session, test_company.id)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    resp = await client.get("/api/v1/enterprise/rbac/roles", headers=headers)
    assert resp.status_code == 200
    codes = {row["code"] for row in resp.json()}
    assert UserRole.COMPANY_ADMIN.value in codes
    assert UserRole.USER.value in codes


@pytest.mark.asyncio
async def test_user_without_cameras_write_cannot_create_camera(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    normal_user: User,
):
    await rbac_service.set_user_primary_role(db_session, normal_user)
    await db_session.commit()

    headers = get_auth_headers(normal_user)
    resp = await client.post(
        "/api/v1/cameras",
        headers=headers,
        json={
            "name": "No Perm Cam",
            "stream_url": "rtsp://x",
            "protocol": "rtsp",
            "company_id": str(test_company.id),
        },
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_user_without_pipelines_write_cannot_create_pipeline(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    normal_user: User,
):
    from app.models.vision import AIModel, Camera

    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        name="User Pipe Cam",
        stream_url="rtsp://x",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="Det",
        model_type="yolov8",
        file_path="/app/models_store/yolov8n.pt",
    )
    db_session.add_all([cam, mdl])
    await rbac_service.set_user_primary_role(db_session, normal_user)
    await db_session.commit()

    headers = get_auth_headers(normal_user)
    resp = await client.post(
        "/api/v1/pipelines",
        headers=headers,
        json={
            "camera_id": str(cam.id),
            "model_id": str(mdl.id),
            "ai_config": {"target_fps": 12},
        },
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_user_without_settings_write_cannot_get_settings(
    client: AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
):
    await rbac_service.set_user_primary_role(db_session, normal_user)
    await db_session.commit()

    headers = get_auth_headers(normal_user)
    resp = await client.get("/api/v1/settings", headers=headers)
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_user_without_models_read_cannot_list_ai_models(
    client: AsyncClient,
    db_session: AsyncSession,
    normal_user: User,
):
    await rbac_service.set_user_primary_role(db_session, normal_user)
    await db_session.commit()

    headers = get_auth_headers(normal_user)
    resp = await client.get("/api/v1/ai-models", headers=headers)
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_user_cannot_create_training_job(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    normal_user: User,
):
    from app.models.ai_studio import Dataset

    ds = Dataset(
        id=uuid4(),
        company_id=test_company.id,
        name="RBAC DS",
        status="ready",
    )
    db_session.add(ds)
    await rbac_service.set_user_primary_role(db_session, normal_user)
    await db_session.commit()

    headers = get_auth_headers(normal_user)
    resp = await client.post(
        "/api/v1/ai-studio/train",
        headers=headers,
        json={"dataset_id": str(ds.id)},
    )
    assert resp.status_code == 403
