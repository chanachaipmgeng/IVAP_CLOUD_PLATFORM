import json
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.setting import CompanySetting
from app.models.tenant import Company
from app.models.user import User
from app.models.vision import AIModel, Camera, Pipeline
from app.services.redis_service import EVENT_CHANNEL
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_list_pipelines_empty(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/pipelines", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, dict) and body.get("items") == []
    assert body.get("total") == 0
    assert body.get("summary") == {
        "running": 0,
        "stopped": 0,
        "error": 0,
        "total": 0,
    }


@pytest.mark.asyncio
async def test_create_pipeline_missing_camera(
    client: AsyncClient, superadmin_user: User
):
    headers = get_auth_headers(superadmin_user)
    response = await client.post(
        "/api/v1/pipelines",
        headers=headers,
        json={
            "camera_id": "00000000-0000-0000-0000-000000000000",
            "model_id": "00000000-0000-0000-0000-000000000000",
        },
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_normal_user_cannot_create_pipeline(
    client: AsyncClient, normal_user: User
):
    headers = get_auth_headers(normal_user)
    response = await client.post(
        "/api/v1/pipelines",
        headers=headers,
        json={
            "camera_id": "00000000-0000-0000-0000-000000000000",
            "model_id": "00000000-0000-0000-0000-000000000000",
        },
    )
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
        company_id=test_company.id,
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
    rows = response.json()["items"]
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
        company_id=test_company.id,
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

    pub = conf._fake_redis._data.get(f"_pub:{EVENT_CHANNEL}", [])
    assert pub, "start pipeline should publish WS control message on events channel"
    evt = json.loads(pub[-1] if isinstance(pub[-1], str) else pub[-1].decode())
    assert evt["event_type"] == "PIPELINE_STARTING"
    assert evt["status"] == "starting"
    assert evt["company_id"] == str(test_company.id)
    assert evt["pipeline_id"] == str(pipe.id)


@pytest.mark.asyncio
async def test_start_pipeline_allowed_when_status_error(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    """หลัง worker ตั้งสถานะ error — ผู้ใช้ยังสตาร์ทใหม่ได้ (ไม่บล็อกเหมือน running)."""
    from tests import conftest as conf

    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        location_id=None,
        name="Cam",
        stream_url="rtsp://x/stream",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="Y",
        model_type="yolov8",
        file_path="/tmp/y.pt",
        version="1",
        config=None,
    )
    pipe = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=mdl.id,
        ai_config=None,
        status="error",
        is_active=False,
    )
    db_session.add(cam)
    db_session.add(mdl)
    db_session.add(pipe)
    await db_session.commit()

    conf._fake_redis._data.pop("ai_vision:task_queue", None)
    conf._fake_redis._data.pop(f"_pub:{EVENT_CHANNEL}", None)

    headers = get_auth_headers(company_admin_user)
    response = await client.post(f"/api/v1/pipelines/{pipe.id}/start", headers=headers)
    assert response.status_code == 200
    assert response.json()["status"] == "starting"


@pytest.mark.asyncio
async def test_get_pipeline_health_stopped(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    from tests import conftest as conf

    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        location_id=None,
        name="H1",
        stream_url="rtsp://x/stream",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="M1",
        model_type="yolov8",
        file_path="/tmp/x.pt",
        version="1",
        config=None,
    )
    pipe = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=mdl.id,
        ai_config=None,
        status="stopped",
        is_active=False,
    )
    db_session.add(cam)
    db_session.add(mdl)
    db_session.add(pipe)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    r = await client.get(f"/api/v1/pipelines/{pipe.id}/health", headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert data["db_status"] == "stopped"
    assert data["worker_heartbeat"] is False
    assert data["healthy"] is True
    await conf._fake_redis.delete(f"ai_vision:pipeline_heartbeat:{pipe.id}")


@pytest.mark.asyncio
async def test_get_pipeline_health_running_with_redis_heartbeat(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    from tests import conftest as conf

    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        location_id=None,
        name="H2",
        stream_url="rtsp://x/stream",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="M2",
        model_type="yolov8",
        file_path="/tmp/y.pt",
        version="1",
        config=None,
    )
    pipe = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=mdl.id,
        ai_config=None,
        status="running",
        is_active=True,
    )
    db_session.add(cam)
    db_session.add(mdl)
    db_session.add(pipe)
    await db_session.commit()

    await conf._fake_redis.set(f"ai_vision:pipeline_heartbeat:{pipe.id}", b"1")

    headers = get_auth_headers(company_admin_user)
    r = await client.get(f"/api/v1/pipelines/{pipe.id}/health", headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert data["db_status"] == "running"
    assert data["worker_heartbeat"] is True
    assert data["healthy"] is True
    await conf._fake_redis.delete(f"ai_vision:pipeline_heartbeat:{pipe.id}")


@pytest.mark.asyncio
async def test_get_pipeline_health_running_missing_heartbeat(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    from tests import conftest as conf

    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        location_id=None,
        name="H3",
        stream_url="rtsp://x/stream",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="M3",
        model_type="yolov8",
        file_path="/tmp/z.pt",
        version="1",
        config=None,
    )
    pipe = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=mdl.id,
        ai_config=None,
        status="running",
        is_active=True,
    )
    db_session.add(cam)
    db_session.add(mdl)
    db_session.add(pipe)
    await db_session.commit()

    await conf._fake_redis.delete(f"ai_vision:pipeline_heartbeat:{pipe.id}")

    headers = get_auth_headers(company_admin_user)
    r = await client.get(f"/api/v1/pipelines/{pipe.id}/health", headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert data["healthy"] is False
    assert data["worker_heartbeat"] is False


@pytest.mark.asyncio
async def test_list_pipelines_status_filter_and_sort(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    """Query params status / sort_by / sort_dir จาก UI ต้องทำงานฝั่ง DB."""
    cam_alpha = Camera(
        id=uuid4(),
        company_id=test_company.id,
        location_id=None,
        name="Alpha Cam",
        stream_url="rtsp://a/stream",
        protocol="rtsp",
    )
    cam_zebra = Camera(
        id=uuid4(),
        company_id=test_company.id,
        location_id=None,
        name="Zebra Cam",
        stream_url="rtsp://z/stream",
        protocol="rtsp",
    )
    cam_err = Camera(
        id=uuid4(),
        company_id=test_company.id,
        location_id=None,
        name="Err Cam",
        stream_url="rtsp://e/stream",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="Model X",
        model_type="yolov8",
        file_path="/tmp/x.pt",
        version="1",
        config=None,
    )
    pipe_stopped = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam_alpha.id,
        model_id=mdl.id,
        ai_config=None,
        status="stopped",
        is_active=False,
    )
    pipe_running = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam_zebra.id,
        model_id=mdl.id,
        ai_config=None,
        status="running",
        is_active=True,
    )
    pipe_error = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam_err.id,
        model_id=mdl.id,
        ai_config=None,
        status="error",
        is_active=False,
    )
    db_session.add(cam_alpha)
    db_session.add(cam_zebra)
    db_session.add(cam_err)
    db_session.add(mdl)
    db_session.add(pipe_stopped)
    db_session.add(pipe_running)
    db_session.add(pipe_error)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)

    r_run = await client.get("/api/v1/pipelines?status=running", headers=headers)
    assert r_run.status_code == 200
    body_run = r_run.json()
    assert body_run["total"] == 1
    assert body_run["items"][0]["id"] == str(pipe_running.id)

    r_stop = await client.get("/api/v1/pipelines?status=stopped", headers=headers)
    assert r_stop.status_code == 200
    assert r_stop.json()["total"] == 1
    assert r_stop.json()["items"][0]["id"] == str(pipe_stopped.id)

    r_err = await client.get("/api/v1/pipelines?status=error", headers=headers)
    assert r_err.status_code == 200
    assert r_err.json()["total"] == 1
    assert r_err.json()["items"][0]["id"] == str(pipe_error.id)

    r_all = await client.get("/api/v1/pipelines", headers=headers)
    assert r_all.status_code == 200
    body_all = r_all.json()
    assert body_all["total"] == 3
    assert body_all["summary"] == {
        "running": 1,
        "stopped": 1,
        "error": 1,
        "total": 3,
    }

    r_run_summary = await client.get(
        "/api/v1/pipelines?status=running", headers=headers
    )
    assert r_run_summary.json()["summary"]["total"] == 3
    assert r_run_summary.json()["total"] == 1

    r_sort = await client.get(
        "/api/v1/pipelines?sort_by=camera_name&sort_dir=asc",
        headers=headers,
    )
    assert r_sort.status_code == 200
    names = [row["camera_name"] for row in r_sort.json()["items"]]
    assert names == ["Alpha Cam", "Err Cam", "Zebra Cam"]

    r_cam = await client.get(
        f"/api/v1/pipelines?camera_id={cam_alpha.id}",
        headers=headers,
    )
    assert r_cam.status_code == 200
    body_cam = r_cam.json()
    assert body_cam["total"] == 1
    assert body_cam["summary"]["total"] == 1
    assert body_cam["summary"]["stopped"] == 1
    assert body_cam["items"][0]["id"] == str(pipe_stopped.id)
    assert body_cam["items"][0]["camera_id"] == str(cam_alpha.id)


async def _seed_shadow_pipeline(
    db_session: AsyncSession,
    *,
    company: Company,
    name_prefix: str,
) -> Pipeline:
    primary_id = uuid4()
    shadow_id = uuid4()
    cam = Camera(
        id=uuid4(),
        company_id=company.id,
        location_id=None,
        name=f"{name_prefix} Cam",
        stream_url=f"rtsp://{name_prefix}/stream",
        protocol="rtsp",
    )
    primary = AIModel(
        id=primary_id,
        company_id=company.id,
        name=f"{name_prefix} Primary",
        model_type="yolov8",
        file_path=f"/app/models_store/{name_prefix}-p.pt",
        version="1",
        config={},
    )
    shadow = AIModel(
        id=shadow_id,
        company_id=company.id,
        name=f"{name_prefix} Shadow",
        model_type="yolov8",
        file_path=f"/app/models_store/{name_prefix}-s.pt",
        version="1",
        config={},
    )
    pipe = Pipeline(
        id=uuid4(),
        company_id=company.id,
        camera_id=cam.id,
        model_id=primary_id,
        shadow_model_id=shadow_id,
        ai_config={},
        status="stopped",
        is_active=False,
    )
    db_session.add_all([cam, primary, shadow, pipe])
    await db_session.commit()
    await db_session.refresh(pipe)
    return pipe


@pytest.mark.asyncio
async def test_shadow_summary_forbidden_for_other_company_pipeline(
    client: AsyncClient,
    db_session: AsyncSession,
    company_admin_user: User,
):
    other_co = Company(
        id=uuid4(),
        name="Other Corp",
        slug="other-corp",
        description="",
    )
    db_session.add(other_co)
    await db_session.commit()
    pipe = await _seed_shadow_pipeline(
        db_session, company=other_co, name_prefix="foreign"
    )

    headers = get_auth_headers(company_admin_user)
    r = await client.get(
        f"/api/v1/pipelines/{pipe.id}/shadow-summary",
        headers=headers,
    )
    assert r.status_code in (403, 404)


@pytest.mark.asyncio
async def test_shadow_summary_ok_for_same_company_pipeline(
    client: AsyncClient,
    db_session: AsyncSession,
    company_admin_user: User,
    test_company: Company,
):
    pipe = await _seed_shadow_pipeline(
        db_session, company=test_company, name_prefix="own"
    )

    headers = get_auth_headers(company_admin_user)
    r = await client.get(
        f"/api/v1/pipelines/{pipe.id}/shadow-summary",
        headers=headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["pipeline_id"] == str(pipe.id)
    assert body["total_frames"] == 0


@pytest.mark.asyncio
async def test_promote_shadow_forbidden_for_other_company_pipeline(
    client: AsyncClient,
    db_session: AsyncSession,
    company_admin_user: User,
):
    other_co = Company(
        id=uuid4(),
        name="Rival Corp",
        slug="rival-corp",
        description="",
    )
    db_session.add(other_co)
    await db_session.commit()
    pipe = await _seed_shadow_pipeline(
        db_session, company=other_co, name_prefix="rival"
    )
    primary_id = pipe.model_id
    shadow_id = pipe.shadow_model_id

    headers = get_auth_headers(company_admin_user)
    r = await client.post(
        f"/api/v1/pipelines/{pipe.id}/promote-shadow",
        headers=headers,
    )
    assert r.status_code in (403, 404)

    await db_session.refresh(pipe)
    assert pipe.model_id == primary_id
    assert pipe.shadow_model_id == shadow_id
