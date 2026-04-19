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
async def test_update_notifications_merges_notification_channels(
    client: AsyncClient, company_admin_user: User,
):
    headers = get_auth_headers(company_admin_user)
    r1 = await client.put(
        "/api/v1/settings/notifications",
        headers=headers,
        json={
            "notification_channels": {
                "telegram": {"bot_token": "t", "chat_id": "c"},
            },
        },
    )
    assert r1.status_code == 200
    r2 = await client.put(
        "/api/v1/settings/notifications",
        headers=headers,
        json={
            "notification_channels": {
                "email": {"enabled": True, "recipients": ["a@b.com"]},
            },
        },
    )
    assert r2.status_code == 200
    ch = r2.json().get("notification_channels") or {}
    assert ch.get("telegram", {}).get("bot_token") == "t"
    assert ch.get("email", {}).get("enabled") is True
    assert "a@b.com" in (ch.get("email", {}).get("recipients") or [])


@pytest.mark.asyncio
async def test_update_ai_config(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.put("/api/v1/settings/ai-config", headers=headers, json={
        "ai_default_config": {"confidence_threshold": 0.7},
    })
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_update_ai_config_merges_partial(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    r1 = await client.put(
        "/api/v1/settings/ai-config",
        headers=headers,
        json={
            "ai_default_config": {
                "confidence_threshold": 0.3,
                "nms_threshold": 0.2,
                "face_threshold": 0.4,
            },
        },
    )
    assert r1.status_code == 200
    r2 = await client.put(
        "/api/v1/settings/ai-config",
        headers=headers,
        json={"ai_default_config": {"confidence_threshold": 0.9}},
    )
    assert r2.status_code == 200
    r3 = await client.get("/api/v1/settings", headers=headers)
    cfg = r3.json()["ai_default_config"] or {}
    assert cfg["confidence_threshold"] == 0.9
    assert cfg["nms_threshold"] == 0.2
    assert cfg["face_threshold"] == 0.4


@pytest.mark.asyncio
async def test_normal_user_cannot_access_settings(client: AsyncClient, normal_user: User):
    headers = get_auth_headers(normal_user)
    response = await client.get("/api/v1/settings", headers=headers)
    assert response.status_code == 403
