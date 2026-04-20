import pytest
from httpx import AsyncClient

from app.models.user import User
from app.services.redis_service import TASK_QUEUE_KEY
from tests.conftest import _fake_redis, get_auth_headers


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
async def test_get_company_usage_stats(client: AsyncClient, superadmin_user: User, company_admin_user: User):
    headers = get_auth_headers(superadmin_user)
    cid = str(company_admin_user.company_id)
    response = await client.get(f"/api/v1/superadmin/companies/{cid}/usage", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["company_id"] == cid
    assert "camera_count" in data
    assert "pipeline_count" in data
    assert "events_last_30d" in data
    assert isinstance(data["camera_count"], int)


@pytest.mark.asyncio
async def test_get_company_usage_stats_not_found(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    fake = "00000000-0000-0000-0000-000000000099"
    response = await client.get(f"/api/v1/superadmin/companies/{fake}/usage", headers=headers)
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_list_platform_users(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    response = await client.get("/api/v1/superadmin/users", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert "items" in data and "total" in data
    assert isinstance(data["items"], list)
    assert data["total"] >= 1


@pytest.mark.asyncio
async def test_company_admin_cannot_list_platform_users(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/superadmin/users", headers=headers)
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_list_ai_models(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    response = await client.get("/api/v1/superadmin/models", headers=headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_superadmin_observability(client: AsyncClient, superadmin_user: User):
    _fake_redis._data.clear()
    await _fake_redis.rpush(TASK_QUEUE_KEY, b"{}", b"{}")
    await _fake_redis.set("ai_vision:worker_heartbeat:test-1", b'{"ok":true}')
    headers = get_auth_headers(superadmin_user)
    response = await client.get("/api/v1/superadmin/observability", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["task_queue_key"] == TASK_QUEUE_KEY
    assert data["task_queue_length"] == 2
    assert data["worker_count"] >= 1
    assert any(h["key"] == "ai_vision:worker_heartbeat:test-1" for h in data["worker_heartbeats"])
