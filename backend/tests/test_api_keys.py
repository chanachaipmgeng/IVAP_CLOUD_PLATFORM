import pytest
from httpx import AsyncClient

from app.models.user import User
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_create_api_key(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/api-keys",
        headers=headers,
        json={"name": "My Integration Key"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "My Integration Key"
    assert data["raw_key"].startswith("aiv_")
    assert data["is_active"] is True
    assert data["prefix"] == data["raw_key"][:10]


@pytest.mark.asyncio
async def test_list_api_keys(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    await client.post(
        "/api/v1/api-keys", headers=headers, json={"name": "Key 1"}
    )
    response = await client.get("/api/v1/api-keys", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data["items"], list)
    assert len(data["items"]) >= 1
    assert "raw_key" not in data["items"][0]


@pytest.mark.asyncio
async def test_revoke_api_key(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    create_resp = await client.post(
        "/api/v1/api-keys", headers=headers, json={"name": "To Revoke"}
    )
    key_id = create_resp.json()["id"]

    response = await client.delete(f"/api/v1/api-keys/{key_id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["is_active"] is False


@pytest.mark.asyncio
async def test_create_api_key_no_auth(client: AsyncClient):
    response = await client.post("/api/v1/api-keys", json={"name": "No Auth"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_api_key_forbidden_for_normal_user(
    client: AsyncClient, normal_user: User
):
    headers = get_auth_headers(normal_user)
    response = await client.post(
        "/api/v1/api-keys", headers=headers, json={"name": "Blocked"}
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_create_api_key_with_scopes(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/api-keys",
        headers=headers,
        json={"name": "Scoped Key", "scopes": ["read:events", "write:cameras"]},
    )
    assert response.status_code == 201
    data = response.json()
    assert "read:events" in data["scopes"]
