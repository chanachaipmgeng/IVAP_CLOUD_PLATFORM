import pytest
from httpx import AsyncClient

from app.models.user import User
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_list_companies(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    response = await client.get("/api/v1/superadmin/companies", headers=headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_create_company(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    response = await client.post("/api/v1/superadmin/companies", headers=headers, json={
        "name": "New Corp", "slug": "new-corp", "description": "A new company",
    })
    assert response.status_code == 201
    assert response.json()["slug"] == "new-corp"


@pytest.mark.asyncio
async def test_create_duplicate_slug(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    await client.post("/api/v1/superadmin/companies", headers=headers, json={
        "name": "Dup Corp", "slug": "dup-corp",
    })
    response = await client.post("/api/v1/superadmin/companies", headers=headers, json={
        "name": "Dup Corp 2", "slug": "dup-corp",
    })
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_company_admin_cannot_access_superadmin(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/superadmin/companies", headers=headers)
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_list_ai_models(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    response = await client.get("/api/v1/superadmin/models", headers=headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)
