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
async def test_login_jwt_includes_assigned_role_code(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    normal_user: User,
):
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
    await db_session.commit()

    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": normal_user.email, "password": "password123"},
    )
    assert resp.status_code == 200
    from app.core.security import decode_access_token

    payload = decode_access_token(resp.json()["access_token"])
    assert payload is not None
    assert payload["role"] == UserRole.USER.value
    assert payload["assigned_role_code"] == UserRole.COMPANY_ADMIN.value
    assert "cameras:write" in payload["permissions"]
    assert "events:write" in payload["permissions"]
    assert "cameras:read" in payload["permissions"]


@pytest.mark.asyncio
async def test_login_jwt_includes_user_permissions(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    normal_user: User,
):
    await rbac_service.ensure_system_roles(db_session, test_company.id)
    await rbac_service.set_user_primary_role(db_session, normal_user)
    await db_session.commit()

    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": normal_user.email, "password": "password123"},
    )
    assert resp.status_code == 200
    from app.core.security import decode_access_token

    payload = decode_access_token(resp.json()["access_token"])
    assert payload is not None
    perms = set(payload["permissions"])
    assert "cameras:read" in perms
    assert "pipelines:read" in perms
    assert "events:read" in perms
    assert "cameras:write" not in perms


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


@pytest.mark.asyncio
async def test_create_and_assign_custom_role(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    company_admin_user: User,
    normal_user: User,
):
    await rbac_service.ensure_system_roles(db_session, test_company.id)
    await db_session.commit()
    headers = get_auth_headers(company_admin_user)

    create = await client.post(
        "/api/v1/enterprise/rbac/roles",
        headers=headers,
        json={
            "code": "analyst",
            "name": "Analyst",
            "permissions": ["events:read", "cameras:read"],
        },
    )
    assert create.status_code == 201
    role_id = create.json()["id"]

    assign = await client.put(
        f"/api/v1/enterprise/rbac/users/{normal_user.id}/assignment",
        headers=headers,
        json={"role_id": role_id},
    )
    assert assign.status_code == 200
    assert assign.json()["role_code"] == "analyst"

    perms = await rbac_service.get_user_permissions(db_session, normal_user)
    assert "events:read" in perms
    assert "cameras:write" not in perms


@pytest.mark.asyncio
async def test_pipelines_saved_view_with_pipelines_read(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    normal_user: User,
):
    await rbac_service.ensure_system_roles(db_session, test_company.id)
    await rbac_service.set_user_primary_role(db_session, normal_user)
    await db_session.commit()

    headers = get_auth_headers(normal_user)
    create = await client.post(
        "/api/v1/enterprise/saved-views",
        headers=headers,
        json={
            "page_key": "pipelines",
            "name": "Running only",
            "filters": {"statusFilter": "running"},
            "is_shared": False,
        },
    )
    assert create.status_code == 201

    listing = await client.get(
        "/api/v1/enterprise/saved-views",
        headers=headers,
        params={"page_key": "pipelines"},
    )
    assert listing.status_code == 200
    assert any(v["name"] == "Running only" for v in listing.json())


@pytest.mark.asyncio
async def test_unsupported_saved_view_page_key_rejected(
    client: AsyncClient,
    company_admin_user: User,
):
    headers = get_auth_headers(company_admin_user)
    resp = await client.post(
        "/api/v1/enterprise/saved-views",
        headers=headers,
        json={
            "page_key": "unknown_page",
            "name": "Bad",
            "filters": {},
            "is_shared": False,
        },
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_normal_user_saved_views_use_events_read_permission(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    normal_user: User,
):
    await rbac_service.ensure_system_roles(db_session, test_company.id)
    await rbac_service.set_user_primary_role(db_session, normal_user)
    await db_session.commit()

    headers = get_auth_headers(normal_user)
    create = await client.post(
        "/api/v1/enterprise/saved-views",
        headers=headers,
        json={
            "page_key": "events",
            "name": "My pending",
            "filters": {"status": "pending"},
            "is_shared": False,
        },
    )
    assert create.status_code == 201

    listing = await client.get(
        "/api/v1/enterprise/saved-views?page_key=events",
        headers=headers,
    )
    assert listing.status_code == 200
    assert any(v["name"] == "My pending" for v in listing.json())


@pytest.mark.asyncio
async def test_platform_users_role_filter_uses_rbac_assignment(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    superadmin_user: User,
    normal_user: User,
):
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
    await db_session.commit()
    assert normal_user.role == UserRole.USER.value

    headers = get_auth_headers(superadmin_user)
    resp = await client.get(
        "/api/v1/superadmin/users",
        headers=headers,
        params={"role": UserRole.COMPANY_ADMIN.value, "q": normal_user.email},
    )
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert any(item["id"] == str(normal_user.id) for item in items)
    matched = next(item for item in items if item["id"] == str(normal_user.id))
    assert matched["assigned_role_code"] == UserRole.COMPANY_ADMIN.value


@pytest.mark.asyncio
async def test_cannot_edit_system_role(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    company_admin_user: User,
):
    await rbac_service.ensure_system_roles(db_session, test_company.id)
    role = (
        await db_session.execute(
            select(Role).where(
                Role.company_id == test_company.id,
                Role.code == UserRole.USER.value,
            )
        )
    ).scalar_one()
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    resp = await client.put(
        f"/api/v1/enterprise/rbac/roles/{role.id}",
        headers=headers,
        json={"permissions": ["events:read"]},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_list_rbac_permissions_catalog(
    client: AsyncClient,
    company_admin_user: User,
):
    headers = get_auth_headers(company_admin_user)
    resp = await client.get("/api/v1/enterprise/rbac/permissions", headers=headers)
    assert resp.status_code == 200
    perms = resp.json()["permissions"]
    assert "cameras:write" in perms
    assert "*" not in perms
