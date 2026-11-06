import pytest
from httpx import AsyncClient

from app.models.user import User
from app.services.redis_service import TASK_QUEUE_KEY
from tests.conftest import _fake_redis, get_auth_headers


@pytest.mark.asyncio
async def test_list_companies(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    response = await client.get("/api/v1/superadmin/companies", headers=headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_list_companies_limit_validation(
    client: AsyncClient, superadmin_user: User
):
    headers = get_auth_headers(superadmin_user)
    ok = await client.get("/api/v1/superadmin/companies?limit=1000", headers=headers)
    assert ok.status_code == 200
    bad = await client.get("/api/v1/superadmin/companies?limit=1001", headers=headers)
    assert bad.status_code == 422


@pytest.mark.asyncio
async def test_create_company(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    response = await client.post(
        "/api/v1/superadmin/companies",
        headers=headers,
        json={
            "name": "New Corp",
            "slug": "new-corp",
            "description": "A new company",
        },
    )
    assert response.status_code == 201
    assert response.json()["slug"] == "new-corp"
    assert response.json()["plan_tier"] == "ppe_starter"
    assert response.json()["max_cameras"] == 1


@pytest.mark.asyncio
async def test_create_duplicate_slug(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    await client.post(
        "/api/v1/superadmin/companies",
        headers=headers,
        json={
            "name": "Dup Corp",
            "slug": "dup-corp",
        },
    )
    response = await client.post(
        "/api/v1/superadmin/companies",
        headers=headers,
        json={
            "name": "Dup Corp 2",
            "slug": "dup-corp",
        },
    )
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_company_admin_cannot_access_superadmin(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/superadmin/companies", headers=headers)
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_get_company_usage_stats(
    client: AsyncClient, superadmin_user: User, company_admin_user: User
):
    headers = get_auth_headers(superadmin_user)
    cid = str(company_admin_user.company_id)
    response = await client.get(
        f"/api/v1/superadmin/companies/{cid}/usage", headers=headers
    )
    assert response.status_code == 200
    data = response.json()
    assert data["company_id"] == cid
    assert "camera_count" in data
    assert "pipeline_count" in data
    assert "events_last_30d" in data
    assert isinstance(data["camera_count"], int)


@pytest.mark.asyncio
async def test_get_company_usage_stats_not_found(
    client: AsyncClient, superadmin_user: User
):
    headers = get_auth_headers(superadmin_user)
    fake = "00000000-0000-0000-0000-000000000099"
    response = await client.get(
        f"/api/v1/superadmin/companies/{fake}/usage", headers=headers
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_list_platform_users(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    response = await client.get("/api/v1/superadmin/users", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert "items" in data and "total" in data
    assert isinstance(data["items"], list)
    assert data["total"] >= 1


@pytest.mark.asyncio
async def test_company_admin_cannot_list_platform_users(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/superadmin/users", headers=headers)
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_list_ai_models(client: AsyncClient, superadmin_user: User):
    headers = get_auth_headers(superadmin_user)
    response = await client.get("/api/v1/superadmin/models", headers=headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_superadmin_observability(client: AsyncClient, superadmin_user: User):
    _fake_redis._data.clear()
    await _fake_redis.rpush(TASK_QUEUE_KEY, b"{}", b"{}")
    await _fake_redis.set("ai_vision:worker_heartbeat:test-1", b'{"ok":true}')
    headers = get_auth_headers(superadmin_user)
    response = await client.get("/api/v1/superadmin/observability", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["task_queue_key"] == TASK_QUEUE_KEY
    assert data["task_queue_length"] == 2
    assert data["worker_count"] >= 1
    assert any(
        h["key"] == "ai_vision:worker_heartbeat:test-1"
        for h in data["worker_heartbeats"]
    )


@pytest.mark.asyncio
async def test_superadmin_upload_weight_unique_name(
    client: AsyncClient, superadmin_user: User, tmp_path, monkeypatch
):
    monkeypatch.setenv("MODELS_STORE_DIR", str(tmp_path))
    headers = get_auth_headers(superadmin_user)
    files = {"file": ("mymodel.pt", b"fake_weights", "application/octet-stream")}
    r = await client.post(
        "/api/v1/superadmin/models/upload-weight", headers=headers, files=files
    )
    assert r.status_code == 200
    data = r.json()
    assert data["file_path"].startswith("/app/models_store/")
    name = data["file_path"].rsplit("/", 1)[-1]
    assert name.endswith("mymodel.pt")
    assert (tmp_path / name).read_bytes() == b"fake_weights"


@pytest.mark.asyncio
async def test_superadmin_model_versions_after_path_change(
    client: AsyncClient, superadmin_user: User, db_session, test_company
):
    from uuid import uuid4

    from app.models.vision import AIModel

    m = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="Versioned",
        model_type="yolov8",
        file_path="/app/models_store/first.pt",
        version="1",
        config={},
    )
    db_session.add(m)
    await db_session.commit()

    headers = get_auth_headers(superadmin_user)
    mid = str(m.id)

    v0 = await client.get(f"/api/v1/superadmin/models/{mid}/versions", headers=headers)
    assert v0.status_code == 200
    assert v0.json()["previous_file_paths"] == []

    r_put = await client.put(
        f"/api/v1/superadmin/models/{mid}",
        headers=headers,
        json={"file_path": "/app/models_store/second.pt"},
    )
    assert r_put.status_code == 200

    v1 = await client.get(f"/api/v1/superadmin/models/{mid}/versions", headers=headers)
    assert v1.status_code == 200
    j = v1.json()
    assert j["current_file_path"] == "/app/models_store/second.pt"
    assert j["previous_file_paths"] == ["/app/models_store/first.pt"]


@pytest.mark.asyncio
async def test_superadmin_model_update_algorithm_and_config(
    client: AsyncClient, superadmin_user: User, db_session, test_company
):
    from uuid import uuid4

    from app.models.vision import AIModel

    m = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="Configurable",
        model_type="yolov8",
        file_path="/app/models_store/test.pt",
        version="1",
        config={},
    )
    db_session.add(m)
    await db_session.commit()

    headers = get_auth_headers(superadmin_user)
    mid = str(m.id)

    r_put = await client.put(
        f"/api/v1/superadmin/models/{mid}",
        headers=headers,
        json={
            "algorithm_code": "safety_helmet",
            "config": {
                "confidence_threshold": 0.55,
                "class_names": ["helmet", "no_helmet"],
            },
        },
    )
    assert r_put.status_code == 200
    body = r_put.json()
    assert body["algorithm_code"] == "safety_helmet"
    assert body["config"]["confidence_threshold"] == 0.55
