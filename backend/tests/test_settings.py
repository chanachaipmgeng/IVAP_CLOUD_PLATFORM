from unittest.mock import AsyncMock, patch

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
    response = await client.put(
        "/api/v1/settings/notifications",
        headers=headers,
        json={
            "notification_enabled": True,
            "webhook_url": "https://hooks.example.com/test",
        },
    )
    assert response.status_code == 200
    assert response.json()["notification_enabled"] is True


@pytest.mark.asyncio
async def test_update_notifications_merges_notification_channels(
    client: AsyncClient,
    company_admin_user: User,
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
async def test_update_notifications_clears_telegram_channel(
    client: AsyncClient,
    company_admin_user: User,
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
                "telegram": None,
                "discord_webhook_url": None,
                "email": {"enabled": False, "recipients": []},
            },
        },
    )
    assert r2.status_code == 200
    ch = r2.json().get("notification_channels") or {}
    assert "telegram" not in ch
    assert "discord_webhook_url" not in ch
    assert ch.get("email", {}).get("recipients") == []
    headers = get_auth_headers(company_admin_user)
    response = await client.put(
        "/api/v1/settings/ai-config",
        headers=headers,
        json={
            "ai_default_config": {"confidence_threshold": 0.7},
        },
    )
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_update_ai_config_merges_partial(
    client: AsyncClient, company_admin_user: User
):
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
async def test_normal_user_cannot_access_settings(
    client: AsyncClient, normal_user: User
):
    headers = get_auth_headers(normal_user)
    response = await client.get("/api/v1/settings", headers=headers)
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_sound_registry_default(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    r = await client.get("/api/v1/settings/sound-registry", headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert data["default_sound"] == "alert"
    assert data["by_type"] == {}
    assert data["toast_seconds"] == 9
    assert data["toast_by_type"] == {}


@pytest.mark.asyncio
async def test_sound_registry_update_and_merge(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    r1 = await client.put(
        "/api/v1/settings/sound-registry",
        headers=headers,
        json={"default_sound": "chime", "by_type": {"fire_alarm": "siren"}},
    )
    assert r1.status_code == 200
    assert r1.json()["default_sound"] == "chime"

    r2 = await client.put(
        "/api/v1/settings/sound-registry",
        headers=headers,
        json={"by_type": {"safety_helmet": "beep"}},
    )
    assert r2.status_code == 200
    by_type = r2.json()["by_type"]
    assert by_type.get("fire_alarm") == "siren"
    assert by_type.get("safety_helmet") == "beep"

    # null clears a single override, default_sound untouched
    r3 = await client.put(
        "/api/v1/settings/sound-registry",
        headers=headers,
        json={"by_type": {"fire_alarm": None}},
    )
    assert r3.status_code == 200
    assert "fire_alarm" not in r3.json()["by_type"]
    assert r3.json()["default_sound"] == "chime"


@pytest.mark.asyncio
async def test_sound_registry_toast_update_and_merge(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    r1 = await client.put(
        "/api/v1/settings/sound-registry",
        headers=headers,
        json={
            "toast_seconds": 12,
            "toast_by_type": {"fire_alarm": 20, "count_updated": 5},
        },
    )
    assert r1.status_code == 200
    assert r1.json()["toast_seconds"] == 12
    assert r1.json()["toast_by_type"]["fire_alarm"] == 20
    assert r1.json()["toast_by_type"]["count_updated"] == 5

    r2 = await client.put(
        "/api/v1/settings/sound-registry",
        headers=headers,
        json={"toast_by_type": {"face_recognition": 8}},
    )
    assert r2.status_code == 200
    assert r2.json()["toast_seconds"] == 12
    assert r2.json()["toast_by_type"]["fire_alarm"] == 20
    assert r2.json()["toast_by_type"]["face_recognition"] == 8

    r3 = await client.put(
        "/api/v1/settings/sound-registry",
        headers=headers,
        json={"toast_by_type": {"fire_alarm": None}},
    )
    assert r3.status_code == 200
    assert "fire_alarm" not in r3.json()["toast_by_type"]
    assert r3.json()["toast_seconds"] == 12
    assert r3.json()["toast_by_type"]["count_updated"] == 5

    # A later sound-only save must keep the toast duration.
    r4 = await client.put(
        "/api/v1/settings/sound-registry",
        headers=headers,
        json={"default_sound": "beep"},
    )
    assert r4.status_code == 200
    assert r4.json()["default_sound"] == "beep"
    assert r4.json()["toast_seconds"] == 12
    assert r4.json()["toast_by_type"]["face_recognition"] == 8


@pytest.mark.asyncio
async def test_sound_registry_rejects_toast_out_of_range(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    too_short = await client.put(
        "/api/v1/settings/sound-registry",
        headers=headers,
        json={"toast_seconds": 2},
    )
    assert too_short.status_code == 422

    too_long = await client.put(
        "/api/v1/settings/sound-registry",
        headers=headers,
        json={"toast_by_type": {"fire_alarm": 31}},
    )
    assert too_long.status_code == 422


@pytest.mark.asyncio
async def test_sound_registry_rejects_unknown_sound(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    r = await client.put(
        "/api/v1/settings/sound-registry",
        headers=headers,
        json={"default_sound": "airhorn"},
    )
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_custom_sound_upload_use_and_delete(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    r = await client.post(
        "/api/v1/settings/sound-registry/sounds",
        headers=headers,
        files={"file": ("horn.wav", b"RIFFxxxxWAVE fake audio bytes", "audio/wav")},
        data={"label": "My Horn"},
    )
    assert r.status_code == 200
    customs = r.json()["custom_sounds"]
    assert len(customs) == 1
    sid = customs[0]["id"]
    assert sid.startswith("custom_")
    assert customs[0]["label"] == "My Horn"
    assert customs[0]["url"].startswith("/tenant-sounds/")

    # The custom id is now a valid selection for the registry.
    r2 = await client.put(
        "/api/v1/settings/sound-registry",
        headers=headers,
        json={"default_sound": sid, "by_type": {"fire_alarm": sid}},
    )
    assert r2.status_code == 200
    assert r2.json()["default_sound"] == sid

    # Deleting the sound drops it and reverts dangling references.
    r3 = await client.delete(
        f"/api/v1/settings/sound-registry/sounds/{sid}", headers=headers
    )
    assert r3.status_code == 200
    assert r3.json()["custom_sounds"] == []
    assert r3.json()["default_sound"] == "alert"
    assert sid not in (r3.json()["by_type"] or {}).values()


@pytest.mark.asyncio
async def test_custom_sound_rejects_bad_extension(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    r = await client.post(
        "/api/v1/settings/sound-registry/sounds",
        headers=headers,
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_custom_sound_delete_missing(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    r = await client.delete(
        "/api/v1/settings/sound-registry/sounds/custom_doesnotexist", headers=headers
    )
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_custom_sound_upload_forbidden_for_normal_user(
    client: AsyncClient,
    normal_user: User,
):
    headers = get_auth_headers(normal_user)
    r = await client.post(
        "/api/v1/settings/sound-registry/sounds",
        headers=headers,
        files={"file": ("horn.wav", b"RIFFxxxx", "audio/wav")},
    )
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_sound_registry_readable_by_normal_user(
    client: AsyncClient, normal_user: User
):
    headers = get_auth_headers(normal_user)
    r = await client.get("/api/v1/settings/sound-registry", headers=headers)
    assert r.status_code == 200
    assert "default_sound" in r.json()


@pytest.mark.asyncio
async def test_sound_registry_write_forbidden_for_normal_user(
    client: AsyncClient,
    normal_user: User,
):
    headers = get_auth_headers(normal_user)
    r = await client.put(
        "/api/v1/settings/sound-registry",
        headers=headers,
        json={"default_sound": "beep"},
    )
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_test_notification_line_requires_token(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    r = await client.post(
        "/api/v1/settings/test-notification",
        headers=headers,
        json={"channel": "line"},
    )
    assert r.status_code == 400
    assert "LINE" in r.json().get("detail", "")


@pytest.mark.asyncio
async def test_test_notification_line_success(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    await client.put(
        "/api/v1/settings/notifications",
        headers=headers,
        json={"line_notify_token": "dummy-line-token"},
    )
    with patch(
        "app.services.notification_service.send_line_notify",
        new_callable=AsyncMock,
        return_value=True,
    ) as mock_line:
        r = await client.post(
            "/api/v1/settings/test-notification",
            headers=headers,
            json={"channel": "line"},
        )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert data["channel"] == "line"
    assert "latency_ms" in data
    mock_line.assert_awaited_once()


@pytest.mark.asyncio
async def test_test_notification_webhook_success(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    await client.put(
        "/api/v1/settings/notifications",
        headers=headers,
        json={"webhook_url": "https://hooks.example.com/x"},
    )
    with patch(
        "app.services.notification_service.send_webhook",
        new_callable=AsyncMock,
        return_value=True,
    ) as mock_wh:
        r = await client.post(
            "/api/v1/settings/test-notification",
            headers=headers,
            json={"channel": "webhook"},
        )
    assert r.status_code == 200
    assert r.json()["success"] is True
    mock_wh.assert_awaited_once()
