import pytest
from httpx import AsyncClient

from app.models.user import User
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_get_feature_flags(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    response = await client.get("/api/v1/superadmin/feature-flags", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert "ENABLE_FACE_RECOGNITION" in data
    assert "ENABLE_AI_STUDIO" in data
    assert isinstance(data["ENABLE_FACE_RECOGNITION"], bool)


@pytest.mark.asyncio
async def test_set_feature_flag(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    response = await client.put(
        "/api/v1/superadmin/feature-flags/ENABLE_AI_STUDIO",
        headers=headers,
        json={"enabled": False},
    )
    assert response.status_code == 200
    assert response.json()["flag"] == "ENABLE_AI_STUDIO"
    assert response.json()["enabled"] is False

    check = await client.get("/api/v1/superadmin/feature-flags", headers=headers)
    assert check.json()["ENABLE_AI_STUDIO"] is False


@pytest.mark.asyncio
async def test_set_unknown_feature_flag(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    response = await client.put(
        "/api/v1/superadmin/feature-flags/UNKNOWN_FLAG",
        headers=headers,
        json={"enabled": True},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_feature_flags_forbidden_for_company_admin(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/superadmin/feature-flags", headers=headers)
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_feature_flags_no_auth(client: AsyncClient):
    response = await client.get("/api/v1/superadmin/feature-flags")
    assert response.status_code == 401
