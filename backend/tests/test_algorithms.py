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
    assert "runtime_ready" in data[0]


@pytest.mark.asyncio
async def test_runtime_ready_for_plugins_and_missing_custom_logic(
    client: AsyncClient, superadmin_user: User, db_session
):
    from app.models.algorithm import AlgorithmDefinition

    headers = get_auth_headers(superadmin_user)
    db_session.add_all(
        [
            AlgorithmDefinition(
                code="people_counting",
                name="Personnel Counting",
                category="crowd_counting",
                description="",
                model_type="custom_logic",
                is_builtin=True,
                is_active=True,
            ),
            AlgorithmDefinition(
                code="smoking_identity",
                name="Smoking Identity",
                category="behavior_analysis",
                description="",
                model_type="custom_logic",
                is_builtin=True,
                is_active=True,
            ),
            AlgorithmDefinition(
                code="no_plugin_rule",
                name="No Plugin",
                category="behavior_analysis",
                description="",
                model_type="custom_logic",
                is_builtin=False,
                is_active=True,
            ),
        ]
    )
    await db_session.commit()

    ready = await client.get("/api/v1/algorithms/people_counting", headers=headers)
    identity = await client.get("/api/v1/algorithms/smoking_identity", headers=headers)
    missing = await client.get("/api/v1/algorithms/no_plugin_rule", headers=headers)
    assert ready.status_code == 200
    assert identity.status_code == 200
    assert missing.status_code == 200
    assert ready.json()["runtime_ready"] is True
    assert identity.json()["runtime_ready"] is True
    assert missing.json()["runtime_ready"] is False


@pytest.mark.asyncio
async def test_license_plate_is_not_runtime_ready(
    client: AsyncClient, superadmin_user: User, db_session
):
    from app.models.algorithm import AlgorithmDefinition

    headers = get_auth_headers(superadmin_user)
    db_session.add(
        AlgorithmDefinition(
            code="license_plate",
            name="License Plate Recognition",
            category="vehicle_traffic",
            description="",
            model_type="yolov8",
            is_builtin=True,
            is_active=True,
        )
    )
    await db_session.commit()
    response = await client.get("/api/v1/algorithms/license_plate", headers=headers)
    assert response.status_code == 200
    assert response.json()["runtime_ready"] is False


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
