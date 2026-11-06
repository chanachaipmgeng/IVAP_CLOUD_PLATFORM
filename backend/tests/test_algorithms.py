import pytest
from httpx import AsyncClient

from app.models.user import User
from tests.conftest import get_auth_headers

ALGO_PAYLOAD = {
    "code": "test_algo_001",
    "name": "Test Algorithm",
    "category": "object_detection",
    "description": "A test algorithm",
    "model_type": "yolov8",
}


@pytest.mark.asyncio
async def test_create_algorithm_as_superadmin(
    client: AsyncClient, superadmin_user: User
):
    headers = get_auth_headers(superadmin_user)
    response = await client.post(
        "/api/v1/algorithms", headers=headers, json=ALGO_PAYLOAD
    )
    assert response.status_code == 201
    data = response.json()
    assert data["code"] == "test_algo_001"
    assert data["category"] == "object_detection"
    assert data["is_active"] is True


@pytest.mark.asyncio
async def test_create_algorithm_forbidden_for_company_admin(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/algorithms", headers=headers, json=ALGO_PAYLOAD
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_list_algorithms(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    await client.post("/api/v1/algorithms", headers=headers, json=ALGO_PAYLOAD)

    response = await client.get("/api/v1/algorithms", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1


@pytest.mark.asyncio
async def test_get_algorithm_by_code(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    await client.post("/api/v1/algorithms", headers=headers, json=ALGO_PAYLOAD)

    response = await client.get("/api/v1/algorithms/test_algo_001", headers=headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Test Algorithm"


@pytest.mark.asyncio
async def test_get_nonexistent_algorithm(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    response = await client.get("/api/v1/algorithms/nonexistent_code", headers=headers)
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_update_algorithm(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    await client.post("/api/v1/algorithms", headers=headers, json=ALGO_PAYLOAD)

    response = await client.put(
        "/api/v1/algorithms/test_algo_001",
        headers=headers,
        json={"name": "Updated Name", "is_active": False},
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Updated Name"
    assert response.json()["is_active"] is False


@pytest.mark.asyncio
async def test_list_algorithms_no_auth(client: AsyncClient):
    response = await client.get("/api/v1/algorithms")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_filter_algorithms_by_category(
    client: AsyncClient, superadmin_user: User
):
    headers = get_auth_headers(superadmin_user)
    await client.post("/api/v1/algorithms", headers=headers, json=ALGO_PAYLOAD)

    response = await client.get(
        "/api/v1/algorithms?category=object_detection", headers=headers
    )
    assert response.status_code == 200
    data = response.json()
    assert all(a["category"] == "object_detection" for a in data)
