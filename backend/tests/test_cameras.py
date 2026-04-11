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
            "rtsp_url": "rtsp://192.168.1.100:554/stream1",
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
            "rtsp_url": "rtsp://192.168.1.101:554/stream1",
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
async def test_create_ai_model(
    client: AsyncClient, superadmin_user: User, test_company
):
    headers = get_auth_headers(superadmin_user)
    response = await client.post(
        "/api/v1/ai-models",
        headers=headers,
        json={
            "name": "YOLOv8 Object Detection",
            "model_type": "yolov8",
            "file_path": "/models/yolov8n.pt",
            "version": "8.0",
            "config": {"confidence_threshold": 0.5},
            "company_id": str(test_company.id),
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "YOLOv8 Object Detection"
    assert data["model_type"] == "yolov8"


@pytest.mark.asyncio
async def test_create_pipeline(
    client: AsyncClient, superadmin_user: User, test_company
):
    headers = get_auth_headers(superadmin_user)

    cam_resp = await client.post(
        "/api/v1/cameras",
        headers=headers,
        json={
            "name": "Pipeline Test Camera",
            "rtsp_url": "rtsp://192.168.1.200:554/stream1",
            "company_id": str(test_company.id),
        },
    )
    camera_id = cam_resp.json()["id"]

    model_resp = await client.post(
        "/api/v1/ai-models",
        headers=headers,
        json={
            "name": "Test Model",
            "model_type": "yolov8",
            "company_id": str(test_company.id),
        },
    )
    model_id = model_resp.json()["id"]

    response = await client.post(
        "/api/v1/pipelines",
        headers=headers,
        json={
            "camera_id": camera_id,
            "model_id": model_id,
            "ai_config": {"confidence": 0.7, "nms_threshold": 0.4},
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["camera_id"] == camera_id
    assert data["model_id"] == model_id
    assert data["status"] == "stopped"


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
            "rtsp_url": "rtsp://192.168.1.150:554/stream1",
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
            "rtsp_url": "rtsp://192.168.1.150:554/stream1",
            "company_id": str(test_company.id),
        },
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
