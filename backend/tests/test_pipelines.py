import pytest
from httpx import AsyncClient

from app.models.user import User
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_list_pipelines_empty(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/pipelines", headers=headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_create_pipeline_missing_camera(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    response = await client.post("/api/v1/pipelines", headers=headers, json={
        "camera_id": "00000000-0000-0000-0000-000000000000",
        "model_id": "00000000-0000-0000-0000-000000000000",
    })
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_normal_user_cannot_create_pipeline(client: AsyncClient, normal_user: User):
    headers = get_auth_headers(normal_user)
    response = await client.post("/api/v1/pipelines", headers=headers, json={
        "camera_id": "00000000-0000-0000-0000-000000000000",
        "model_id": "00000000-0000-0000-0000-000000000000",
    })
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_list_company_ai_models(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/ai-models", headers=headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)
