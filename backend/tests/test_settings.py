import pytest
from httpx import AsyncClient

from app.models.user import User
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_get_settings(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/settings", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert "notification_enabled" in data


@pytest.mark.asyncio
async def test_update_notifications(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.put("/api/v1/settings/notifications", headers=headers, json={
        "notification_enabled": True,
        "webhook_url": "https://hooks.example.com/test",
    })
    assert response.status_code == 200
    assert response.json()["notification_enabled"] is True


@pytest.mark.asyncio
async def test_update_ai_config(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.put("/api/v1/settings/ai-config", headers=headers, json={
        "ai_default_config": {"confidence_threshold": 0.7},
    })
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_normal_user_cannot_access_settings(client: AsyncClient, normal_user: User):
    headers = get_auth_headers(normal_user)
    response = await client.get("/api/v1/settings", headers=headers)
    assert response.status_code == 403
