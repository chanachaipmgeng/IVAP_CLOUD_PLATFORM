import json
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.setting import CompanySetting
from app.models.user import User
from app.models.vision import AIModel, Camera, Pipeline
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


@pytest.mark.asyncio
async def test_list_pipelines_includes_model_type(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        location_id=None,
        name="Gate",
        stream_url="rtsp://192.168.0.1/stream",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="InsightFace",
        model_type="insightface",
        file_path="buffalo_l",
        version="1.0",
        config=None,
    )
    pipe = Pipeline(
        id=uuid4(),
        camera_id=cam.id,
        model_id=mdl.id,
        ai_config={"target_fps": 5},
        status="stopped",
        is_active=False,
    )
    db_session.add(cam)
    db_session.add(mdl)
    db_session.add(pipe)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/pipelines", headers=headers)
    assert response.status_code == 200
    rows = response.json()
    match = next((r for r in rows if r["id"] == str(pipe.id)), None)
    assert match is not None
    assert match.get("model_type") == "insightface"
    assert match.get("camera_name") == "Gate"
    assert match.get("model_name") == "InsightFace"
    assert match.get("camera_protocol") == "rtsp"
    assert match.get("location_name") is None
    assert match.get("camera_stream_url") == "rtsp://192.168.0.1/stream"


@pytest.mark.asyncio
async def test_start_pipeline_injects_company_face_threshold(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    from sqlalchemy import select

    from tests import conftest as conf

    res_cs = await db_session.execute(
        select(CompanySetting).where(CompanySetting.company_id == test_company.id)
    )
    cs = res_cs.scalar_one_or_none()
    if cs is None:
        cs = CompanySetting(
            id=uuid4(),
            company_id=test_company.id,
            notification_enabled=False,
            ai_default_config={"face_threshold": 0.77},
        )
        db_session.add(cs)
    else:
        cs.ai_default_config = {**(cs.ai_default_config or {}), "face_threshold": 0.77}
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        location_id=None,
        name="Lobby",
        stream_url="rtsp://192.168.0.2/stream",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="IF",
        model_type="insightface",
        file_path="buffalo_l",
        version="1.0",
        config=None,
    )
    pipe = Pipeline(
        id=uuid4(),
        camera_id=cam.id,
        model_id=mdl.id,
        ai_config={"target_fps": 5},
        status="stopped",
        is_active=False,
    )
    db_session.add(cam)
    db_session.add(mdl)
    db_session.add(pipe)
    await db_session.commit()

    conf._fake_redis._data.pop("ai_vision:task_queue", None)

    headers = get_auth_headers(company_admin_user)
    response = await client.post(f"/api/v1/pipelines/{pipe.id}/start", headers=headers)
    assert response.status_code == 200

    q = conf._fake_redis._data.get("ai_vision:task_queue", [])
    assert q
    raw = q[-1]
    if isinstance(raw, bytes):
        raw = raw.decode()
    payload = json.loads(raw)
    assert payload["action"] == "start"
    assert payload["ai_config"].get("face_threshold") == 0.77
