import pytest
from httpx import AsyncClient

from app.models.user import User
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_create_camera(
    client: AsyncClient, superadmin_user: User, test_company
):
    headers = get_auth_headers(superadmin_user)
    response = await client.post(
        "/api/v1/cameras",
        headers=headers,
        json={
            "name": "Front Door Camera",
            "stream_url": "rtsp://192.168.1.100:554/stream1",
            "protocol": "rtsp",
            "description": "Main entrance camera",
            "company_id": str(test_company.id),
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Front Door Camera"
    assert data["company_id"] == str(test_company.id)


@pytest.mark.asyncio
async def test_list_cameras(
    client: AsyncClient, superadmin_user: User, test_company
):
    headers = get_auth_headers(superadmin_user)

    await client.post(
        "/api/v1/cameras",
        headers=headers,
        json={
            "name": "Camera A",
            "stream_url": "rtsp://192.168.1.101:554/stream1",
            "protocol": "rtsp",
            "company_id": str(test_company.id),
        },
    )

    response = await client.get(
        f"/api/v1/cameras?company_id={test_company.id}",
        headers=headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1


@pytest.mark.asyncio
async def test_company_admin_create_camera(
    client: AsyncClient, company_admin_user: User, test_company
):
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/cameras",
        headers=headers,
        json={
            "name": "Admin Camera",
            "stream_url": "rtsp://192.168.1.150:554/stream1",
            "protocol": "rtsp",
            "company_id": str(test_company.id),
        },
    )
    assert response.status_code == 201


@pytest.mark.asyncio
async def test_normal_user_cannot_create_camera(
    client: AsyncClient, normal_user: User, test_company
):
    headers = get_auth_headers(normal_user)
    response = await client.post(
        "/api/v1/cameras",
        headers=headers,
        json={
            "name": "Blocked Camera",
            "stream_url": "rtsp://192.168.1.150:554/stream1",
            "protocol": "rtsp",
        },
    )
    assert response.status_code == 403
