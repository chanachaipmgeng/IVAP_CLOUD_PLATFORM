import pytest
from httpx import AsyncClient

from app.models.user import User
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, superadmin_user: User):
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "superadmin@test.com", "password": "password123"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient, superadmin_user: User):
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "superadmin@test.com", "password": "wrongpassword"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_login_nonexistent_user(client: AsyncClient):
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@test.com", "password": "password123"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_register_by_superadmin(
    client: AsyncClient, superadmin_user: User, test_company
):
    headers = get_auth_headers(superadmin_user)
    response = await client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "email": "newuser@test-corp.com",
            "password": "Str0ng-Register-Pass",
            "full_name": "New User",
            "role": "user",
            "company_id": str(test_company.id),
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "newuser@test-corp.com"
    assert data["role"] == "user"


@pytest.mark.asyncio
async def test_register_forbidden_for_non_superadmin(
    client: AsyncClient, company_admin_user: User, test_company
):
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "email": "another@test-corp.com",
            "password": "password123",
            "full_name": "Another User",
            "role": "user",
            "company_id": str(test_company.id),
        },
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_access_request_public(client: AsyncClient):
    response = await client.post(
        "/api/v1/auth/access-request",
        json={
            "email": "new.tenant@example.com",
            "full_name": "Jane Doe",
            "company_name": "Acme Security",
            "phone": "+66123456789",
            "message": "Need 10 cameras",
        },
    )
    assert response.status_code == 202
    assert "message" in response.json()


@pytest.mark.asyncio
async def test_forgot_password_public(client: AsyncClient, superadmin_user: User):
    response = await client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "superadmin@test.com"},
    )
    assert response.status_code == 202
    assert "message" in response.json()


@pytest.mark.asyncio
async def test_forgot_password_unknown_email_still_202(client: AsyncClient):
    response = await client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "nobody@example.com"},
    )
    assert response.status_code == 202


@pytest.mark.asyncio
async def test_get_me(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    response = await client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "superadmin@test.com"


@pytest.mark.asyncio
async def test_get_me_unauthorized(client: AsyncClient):
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401
