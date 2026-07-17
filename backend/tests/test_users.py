import pytest
from httpx import AsyncClient

from app.models.user import User
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_list_users_as_company_admin(
    client: AsyncClient, company_admin_user: User, normal_user: User
):
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/users", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1
    assert isinstance(data["items"], list)


@pytest.mark.asyncio
async def test_list_users_as_superadmin_requires_company_id(
    client: AsyncClient, superadmin_user: User
):
    headers = get_auth_headers(superadmin_user)
    response = await client.get("/api/v1/users", headers=headers)
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_list_users_as_superadmin_with_company_id(
    client: AsyncClient, superadmin_user: User, test_company, normal_user: User
):
    headers = get_auth_headers(superadmin_user)
    response = await client.get(
        f"/api/v1/users?company_id={test_company.id}", headers=headers
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1


@pytest.mark.asyncio
async def test_get_user_detail(
    client: AsyncClient, company_admin_user: User, normal_user: User
):
    headers = get_auth_headers(company_admin_user)
    response = await client.get(
        f"/api/v1/users/{normal_user.id}", headers=headers
    )
    assert response.status_code == 200
    assert response.json()["email"] == normal_user.email


@pytest.mark.asyncio
async def test_get_user_from_another_company_forbidden(
    client: AsyncClient, company_admin_user: User, superadmin_user: User
):
    headers = get_auth_headers(company_admin_user)
    response = await client.get(
        f"/api/v1/users/{superadmin_user.id}", headers=headers
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_update_user(
    client: AsyncClient, company_admin_user: User, normal_user: User
):
    headers = get_auth_headers(company_admin_user)
    response = await client.put(
        f"/api/v1/users/{normal_user.id}",
        headers=headers,
        json={"full_name": "Updated Name"},
    )
    assert response.status_code == 200
    assert response.json()["full_name"] == "Updated Name"


@pytest.mark.asyncio
async def test_deactivate_user(
    client: AsyncClient, company_admin_user: User, normal_user: User
):
    headers = get_auth_headers(company_admin_user)
    response = await client.delete(
        f"/api/v1/users/{normal_user.id}", headers=headers
    )
    assert response.status_code == 200
    assert response.json()["is_active"] is False


@pytest.mark.asyncio
async def test_cannot_deactivate_self(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    response = await client.delete(
        f"/api/v1/users/{company_admin_user.id}", headers=headers
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_normal_user_cannot_list_users(
    client: AsyncClient, normal_user: User
):
    headers = get_auth_headers(normal_user)
    response = await client.get("/api/v1/users", headers=headers)
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_clear_face_embedding(
    client: AsyncClient, company_admin_user: User, normal_user: User
):
    headers = get_auth_headers(company_admin_user)
    response = await client.delete(
        f"/api/v1/users/{normal_user.id}/face", headers=headers
    )
    assert response.status_code == 200
    data = response.json()
    assert data["has_face_enrolled"] is False


@pytest.mark.asyncio
async def test_list_users_includes_assigned_role(
    client: AsyncClient,
    db_session,
    test_company,
    company_admin_user: User,
    normal_user: User,
):
    from app.services import rbac_service

    await rbac_service.ensure_system_roles(db_session, test_company.id)
    await db_session.commit()
    headers = get_auth_headers(company_admin_user)

    create = await client.post(
        "/api/v1/enterprise/rbac/roles",
        headers=headers,
        json={
            "code": "analyst",
            "name": "Analyst",
            "permissions": ["events:read"],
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

    response = await client.get("/api/v1/users", headers=headers)
    assert response.status_code == 200
    item = next(i for i in response.json()["items"] if i["id"] == str(normal_user.id))
    assert item["assigned_role_code"] == "analyst"
    assert item["assigned_role_name"] == "Analyst"


@pytest.mark.asyncio
async def test_update_my_profile(client: AsyncClient, normal_user: User):
    headers = get_auth_headers(normal_user)
    response = await client.put(
        "/api/v1/users/me",
        headers=headers,
        json={
            "full_name": "Updated Display Name",
            "employee_profile": {
                "phone": "0812345678",
                "department": "Safety",
                "job_title": "Inspector",
            },
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["full_name"] == "Updated Display Name"
    assert body["phone"] == "0812345678"
    assert body["department"] == "Safety"
    assert body["job_title"] == "Inspector"
