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
