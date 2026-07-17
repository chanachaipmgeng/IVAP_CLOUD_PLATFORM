import pytest
from httpx import AsyncClient

from app.models.user import User
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_create_user_as_company_admin(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "email": "newuser@test-corp.com",
            "password": "securepass123",
            "full_name": "New User",
            "role": "user",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "newuser@test-corp.com"
    assert data["role"] == "user"
    assert data["company_id"] == str(company_admin_user.company_id)


@pytest.mark.asyncio
async def test_create_user_as_company_admin_cannot_create_superadmin(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "email": "hacker@test.com",
            "password": "securepass123",
            "full_name": "Hacker",
            "role": "superadmin",
        },
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_create_user_forbidden_for_normal_user(
    client: AsyncClient, normal_user: User
):
    headers = get_auth_headers(normal_user)
    response = await client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "email": "blocked@test.com",
            "password": "securepass123",
            "full_name": "Blocked",
            "role": "user",
        },
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_create_user_no_auth(client: AsyncClient):
    response = await client.post(
        "/api/v1/users",
        json={
            "email": "anon@test.com",
            "password": "securepass123",
            "full_name": "Anon",
            "role": "user",
        },
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_user_duplicate_email(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    payload = {
        "email": "duplicate@test-corp.com",
        "password": "securepass123",
        "full_name": "First",
        "role": "user",
    }
    resp1 = await client.post("/api/v1/users", headers=headers, json=payload)
    assert resp1.status_code == 201

    resp2 = await client.post("/api/v1/users", headers=headers, json=payload)
    assert resp2.status_code == 409


@pytest.mark.asyncio
async def test_create_user_invalid_email(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "email": "not-an-email",
            "password": "securepass123",
            "full_name": "Bad Email",
            "role": "user",
        },
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_platform_superadmin_as_superadmin(
    client: AsyncClient,
    superadmin_user: User,
):
    headers = get_auth_headers(superadmin_user)
    response = await client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "email": "new.platform.admin@ivap.io",
            "password": "securepass123",
            "full_name": "New Platform Admin",
            "role": "superadmin",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "new.platform.admin@ivap.io"
    assert body["role"] == "superadmin"
    assert body["company_id"] is None


@pytest.mark.asyncio
async def test_create_user_password_too_short(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "email": "short@test.com",
            "password": "123",
            "full_name": "Short Pass",
            "role": "user",
        },
    )
    assert response.status_code == 422
