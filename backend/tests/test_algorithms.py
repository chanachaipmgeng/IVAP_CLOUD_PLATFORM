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
async def test_yolo_runtime_ready_follows_weights_on_disk(
    client: AsyncClient,
    company_admin_user: User,
    db_session,
    tmp_path,
    monkeypatch,
):
    from app.models.algorithm import AlgorithmDefinition
    from app.models.tenant import Company
    from app.models.vision import AIModel

    monkeypatch.setenv("MODELS_STORE_DIR", str(tmp_path))
    headers = get_auth_headers(company_admin_user)
    codes = {
        "safety_helmet": "yolov8",
        "fire_alarm": "yolov8",
        "license_plate": "yolov8",
        "pedestrian_intrusion": "yolov8",
        "fall_detection": "yolov8_pose",
        "face_capture": "insightface",
    }
    db_session.add_all(
        AlgorithmDefinition(
            code=code,
            name=code,
            category="safety_ppe",
            description="",
            model_type=model_type,
            is_builtin=True,
            is_active=True,
        )
        for code, model_type in codes.items()
    )
    other = Company(name="Other Co", slug="other-co")
    db_session.add(other)
    await db_session.flush()

    def model(company_id, file_name, code, **kwargs):
        return AIModel(
            company_id=company_id,
            name=file_name,
            model_type="yolov8",
            file_path=f"/app/models_store/{file_name}",
            algorithm_code=code,
            **kwargs,
        )

    mine = company_admin_user.company_id
    db_session.add_all(
        [
            model(
                mine, "test_base.pt", None, config={"cascade_role": "person_detection"}
            ),
            model(mine, "test_ppe.pt", "safety_helmet"),
            model(mine, "test_inactive.pt", "license_plate", is_active=False),
            model(other.id, "test_fire.pt", "fire_alarm"),
        ]
    )
    await db_session.commit()

    async def ready() -> set[str]:
        response = await client.get("/api/v1/algorithms", headers=headers)
        assert response.status_code == 200
        return {row["code"] for row in response.json() if row["runtime_ready"]}

    # Rows alone are not enough: no weight file exists yet.
    assert await ready() == {"face_capture"}

    for name in ("test_base.pt", "test_ppe.pt", "test_inactive.pt", "test_fire.pt"):
        (tmp_path / name).write_bytes(b"weights")
    # Another company's fire model and an inactive plate model do not count.
    assert await ready() == {"face_capture", "pedestrian_intrusion", "safety_helmet"}


def test_base_detector_algorithms_are_seeded_yolo_entries():
    from app.services.algorithm_service import _BASE_DETECTOR_ALGORITHMS
    from scripts.seed_algorithms import ALGORITHMS

    yolo = {a["code"] for a in ALGORITHMS if a["model_type"] == "yolov8"}
    assert yolo >= _BASE_DETECTOR_ALGORITHMS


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
