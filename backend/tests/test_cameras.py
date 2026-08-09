import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID, uuid4

from app.main import app
from app.models.user import User, UserRole
from app.models.vision import Camera
from app.models.tenant import Company
from app.services.camera_service import restore_browser_feed_meta_if_missing
from app.services.redis_service import RedisService, browser_feed_meta_key
from app.utils.browser_feed import format_browser_stream_url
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
    assert isinstance(data, dict)
    assert "items" in data and "total" in data
    assert isinstance(data["items"], list)
    assert len(data["items"]) >= 1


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


@pytest.mark.asyncio
async def test_start_camera_preview_company_admin(
    client: AsyncClient, company_admin_user: User, test_company
):
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/cameras/preview/start",
        headers=headers,
        json={
            "stream_url": "rtsp://127.0.0.1:8554/test",
            "protocol": "rtsp",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert "preview_session_id" in data


@pytest.mark.asyncio
async def test_start_camera_preview_superadmin_requires_company(
    client: AsyncClient, superadmin_user: User
):
    headers = get_auth_headers(superadmin_user)
    response = await client.post(
        "/api/v1/cameras/preview/start",
        headers=headers,
        json={"stream_url": "rtsp://127.0.0.1:8554/x", "protocol": "rtsp"},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_start_camera_preview_browser_not_supported(
    client: AsyncClient, company_admin_user: User, test_company
):
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/cameras/preview/start",
        headers=headers,
        json={
            "stream_url": "browser://00000000-0000-4000-8000-000000000001",
            "protocol": "browser",
        },
    )
    assert response.status_code == 400
    assert "browser" in response.json().get("detail", "").lower()


@pytest.mark.asyncio
async def test_start_camera_preview_superadmin_with_company(
    client: AsyncClient, superadmin_user: User, test_company
):
    headers = get_auth_headers(superadmin_user)
    response = await client.post(
        f"/api/v1/cameras/preview/start?company_id={test_company.id}",
        headers=headers,
        json={"stream_url": "rtsp://127.0.0.1:8554/x", "protocol": "rtsp"},
    )
    assert response.status_code == 201


@pytest.mark.asyncio
async def test_normal_user_cannot_start_camera_preview(
    client: AsyncClient, normal_user: User
):
    headers = get_auth_headers(normal_user)
    response = await client.post(
        "/api/v1/cameras/preview/start",
        headers=headers,
        json={"stream_url": "rtsp://127.0.0.1:8554/x", "protocol": "rtsp"},
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_stop_camera_preview_not_found(
    client: AsyncClient, company_admin_user: User, test_company
):
    from uuid import uuid4

    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        f"/api/v1/cameras/preview/{uuid4()}/stop",
        headers=headers,
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_stop_camera_preview_success_returns_json(
    client: AsyncClient, company_admin_user: User, test_company
):
    headers = get_auth_headers(company_admin_user)
    start = await client.post(
        "/api/v1/cameras/preview/start",
        headers=headers,
        json={"stream_url": "rtsp://127.0.0.1:8554/x", "protocol": "rtsp"},
    )
    assert start.status_code == 201
    sid = start.json()["preview_session_id"]
    stop = await client.post(
        f"/api/v1/cameras/preview/{sid}/stop",
        headers=headers,
    )
    assert stop.status_code == 200
    body = stop.json()
    assert body.get("stopped") is True
    assert body.get("preview_session_id") == sid


@pytest.mark.asyncio
async def test_get_camera_preview_status_active(
    client: AsyncClient, company_admin_user: User, test_company
):
    headers = get_auth_headers(company_admin_user)
    start = await client.post(
        "/api/v1/cameras/preview/start",
        headers=headers,
        json={"stream_url": "rtsp://127.0.0.1:8554/x", "protocol": "rtsp"},
    )
    assert start.status_code == 201
    sid = start.json()["preview_session_id"]
    status = await client.get(
        f"/api/v1/cameras/preview/{sid}/status",
        headers=headers,
    )
    assert status.status_code == 200
    body = status.json()
    assert body["preview_session_id"] == sid
    assert body["status"] == "active"
    assert body.get("preview_error") is None


@pytest.mark.asyncio
async def test_upload_camera_stream_file(
    client: AsyncClient, superadmin_user: User, test_company, tmp_path, monkeypatch
):
    monkeypatch.setenv("CAMERA_STREAMS_DIR", str(tmp_path))
    headers = get_auth_headers(superadmin_user)
    create = await client.post(
        "/api/v1/cameras",
        headers=headers,
        json={
            "name": "VOD Cam",
            "stream_url": "rtsp://placeholder/x",
            "protocol": "rtsp",
            "company_id": str(test_company.id),
        },
    )
    assert create.status_code == 201
    cid = create.json()["id"]
    files = {"file": ("clip.mp4", b"\x00\x00\x00\x18ftypmp42", "video/mp4")}
    resp = await client.post(
        f"/api/v1/cameras/{cid}/stream-upload",
        headers=headers,
        files=files,
        params={"company_id": str(test_company.id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["protocol"] == "file"
    assert str(cid) in data["stream_url"]


@pytest.mark.asyncio
async def test_upload_camera_preview_image(
    client: AsyncClient, superadmin_user: User, test_company, tmp_path, monkeypatch
):
    monkeypatch.setenv("CAMERA_PREVIEW_DIR", str(tmp_path))
    headers = get_auth_headers(superadmin_user)
    create = await client.post(
        "/api/v1/cameras",
        headers=headers,
        json={
            "name": "Thumb Cam",
            "stream_url": "rtsp://192.168.1.200:554/stream1",
            "protocol": "rtsp",
            "company_id": str(test_company.id),
        },
    )
    assert create.status_code == 201
    cid = create.json()["id"]
    files = {"file": ("snap.jpg", b"\xff\xd8\xff\xd9", "image/jpeg")}
    resp = await client.post(
        f"/api/v1/cameras/{cid}/preview-image",
        headers=headers,
        files=files,
        params={"company_id": str(test_company.id)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["preview_image_url"] is not None
    assert data["preview_image_url"].startswith("/camera-previews/")


@pytest.mark.asyncio
async def test_update_camera_stream_url_stops_running_pipelines(
    client: AsyncClient,
    db_session: AsyncSession,
    superadmin_user: User,
    test_company,
):
    from app.models.vision import AIModel, Pipeline

    headers = get_auth_headers(superadmin_user)
    create = await client.post(
        "/api/v1/cameras",
        headers=headers,
        json={
            "name": "Stream Change Cam",
            "stream_url": "rtsp://192.168.1.50:554/stream",
            "protocol": "rtsp",
            "company_id": str(test_company.id),
        },
    )
    assert create.status_code == 201
    cam_id = create.json()["id"]

    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="YOLO",
        model_type="yolov8",
        file_path="/app/models_store/yolov8n.pt",
        version="1",
    )
    pipe = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=UUID(cam_id),
        model_id=mdl.id,
        ai_config={},
        status="running",
        is_active=True,
    )
    db_session.add(mdl)
    db_session.add(pipe)
    await db_session.commit()

    resp = await client.put(
        f"/api/v1/cameras/{cam_id}",
        headers=headers,
        params={"company_id": str(test_company.id)},
        json={"stream_url": "rtsp://192.168.1.99:554/new"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["pipelines_stopped"] == 1

    await db_session.refresh(pipe)
    assert pipe.status == "stopped"


@pytest.mark.asyncio
async def test_create_browser_camera(
    client: AsyncClient, superadmin_user: User, test_company
):
    headers = get_auth_headers(superadmin_user)
    response = await client.post(
        "/api/v1/cameras",
        headers=headers,
        json={
            "name": "Phone Cam",
            "stream_url": "",
            "protocol": "browser",
            "company_id": str(test_company.id),
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["protocol"] == "browser"
    assert data["stream_url"].startswith("browser://")


@pytest.mark.asyncio
async def test_restore_browser_feed_meta_when_redis_missing(
    db_session: AsyncSession,
    test_company: Company,
):
    """เมตา Redis หาย — กู้จาก DB แล้ว ingest WS ตรวจ meta ได้"""
    fid = uuid4()
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        name="Browser restore",
        stream_url=format_browser_stream_url(fid),
        protocol="browser",
    )
    db_session.add(cam)
    await db_session.commit()

    redis = app.state.redis
    await redis.delete(browser_feed_meta_key(str(fid)))

    ok = await restore_browser_feed_meta_if_missing(
        db_session,
        redis,
        str(fid),
        str(test_company.id),
        UserRole.COMPANY_ADMIN.value,
    )
    assert ok is True
    meta = await RedisService(redis).get_browser_feed_meta(str(fid))
    assert meta is not None
    assert meta["company_id"] == str(test_company.id)
    assert meta["camera_id"] == str(cam.id)


@pytest.mark.asyncio
async def test_get_camera_recordings_empty(
    client: AsyncClient, superadmin_user: User, test_company
):
    headers = get_auth_headers(superadmin_user)
    create = await client.post(
        "/api/v1/cameras",
        headers=headers,
        json={
            "name": "Rec Cam",
            "stream_url": "rtsp://127.0.0.1/x",
            "protocol": "rtsp",
            "company_id": str(test_company.id),
        },
    )
    assert create.status_code == 201
    cid = create.json()["id"]
    resp = await client.get(
        f"/api/v1/cameras/{cid}/recordings",
        headers=headers,
        params={
            "date": "2024-06-15",
            "start_date": "2024-06-15T00:00:00+00:00",
            "end_date": "2024-06-16T00:00:00+00:00",
            "company_id": str(test_company.id),
            "skip": 0,
            "limit": 20,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 0
    assert data["items"] == []


@pytest.mark.asyncio
async def test_get_camera_recordings_pagination_and_page_cache(
    client: AsyncClient,
    superadmin_user: User,
    test_company,
    db_session: AsyncSession,
):
    from datetime import datetime, timedelta, timezone
    from uuid import UUID

    from sqlalchemy import update

    from app.models.vision import VideoRecording

    headers = get_auth_headers(superadmin_user)
    create = await client.post(
        "/api/v1/cameras",
        headers=headers,
        json={
            "name": "Rec Cam 2",
            "stream_url": "rtsp://127.0.0.1/y",
            "protocol": "rtsp",
            "company_id": str(test_company.id),
        },
    )
    assert create.status_code == 201
    cid = create.json()["id"]
    date_str = "2024-06-15"
    cam_id = UUID(cid)
    base_dt = datetime(2024, 6, 15, 0, 0, 0, tzinfo=timezone.utc)
    for i, name in enumerate(("00_00_01.mp4", "00_00_02.mp4", "00_00_03.mp4")):
        rec = VideoRecording(
            camera_id=cam_id,
            company_id=test_company.id,
            file_path=f"/clips/{cid}/{date_str}/{name}",
            start_time=name.split(".")[0].replace("_", ":"),
            size_bytes=1,
            recording_type="vod",
        )
        db_session.add(rec)
        await db_session.flush()
        await db_session.execute(
            update(VideoRecording)
            .where(VideoRecording.id == rec.id)
            .values(created_at=base_dt + timedelta(seconds=i + 1))
        )
    await db_session.commit()

    base = {
        "date": date_str,
        "start_date": "2024-06-15T00:00:00+00:00",
        "end_date": "2024-06-16T00:00:00+00:00",
        "company_id": str(test_company.id),
    }

    r1 = await client.get(
        f"/api/v1/cameras/{cid}/recordings",
        headers=headers,
        params={**base, "skip": 0, "limit": 2},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["total"] == 3
    assert len(d1["items"]) == 2

    r1b = await client.get(
        f"/api/v1/cameras/{cid}/recordings",
        headers=headers,
        params={**base, "skip": 0, "limit": 2},
    )
    assert r1b.status_code == 200
    assert r1b.json() == d1

    r2 = await client.get(
        f"/api/v1/cameras/{cid}/recordings",
        headers=headers,
        params={**base, "skip": 2, "limit": 2},
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["total"] == 3
    assert len(d2["items"]) == 1
    assert d2["items"][0]["filename"] == "00_00_01.mp4"


@pytest.mark.asyncio
async def test_get_camera_recordings_db_index_ignores_filesystem(
    client: AsyncClient,
    superadmin_user: User,
    test_company,
    tmp_path,
    db_session: AsyncSession,
):
    """Playback ดึงจาก ``video_recordings`` เท่านั้น — ไฟล์บนดิสก์ที่ไม่มีแถวในดัชนีไม่นับ."""
    from datetime import datetime, timezone
    from uuid import UUID

    from sqlalchemy import update

    from app.models.vision import VideoRecording

    headers = get_auth_headers(superadmin_user)
    create = await client.post(
        "/api/v1/cameras",
        headers=headers,
        json={
            "name": "Rec Cam DB",
            "stream_url": "rtsp://127.0.0.1/db",
            "protocol": "rtsp",
            "company_id": str(test_company.id),
        },
    )
    assert create.status_code == 201
    cid = create.json()["id"]
    date_str = "2024-06-15"
    day_dir = tmp_path / str(cid) / date_str
    day_dir.mkdir(parents=True)
    (day_dir / "12_00_00.mp4").write_bytes(b"disk-only")

    cam_id = UUID(cid)
    rec_time = datetime(2024, 6, 15, 14, 30, 0, tzinfo=timezone.utc)
    rec = VideoRecording(
        camera_id=cam_id,
        company_id=test_company.id,
        file_path=f"/clips/{cid}/{date_str}/from_db_only.mp4",
        start_time="14:30:00",
        size_bytes=10,
        recording_type="event",
    )
    db_session.add(rec)
    await db_session.commit()
    await db_session.execute(
        update(VideoRecording).where(VideoRecording.id == rec.id).values(created_at=rec_time)
    )
    await db_session.commit()

    base = {
        "date": date_str,
        "start_date": "2024-06-15T00:00:00+00:00",
        "end_date": "2024-06-16T00:00:00+00:00",
        "company_id": str(test_company.id),
        "skip": 0,
        "limit": 20,
    }

    r_db = await client.get(
        f"/api/v1/cameras/{cid}/recordings",
        headers=headers,
        params=base,
    )
    assert r_db.status_code == 200
    body = r_db.json()
    assert body["total"] == 1
    assert body["items"][0]["source"] == "event"
    assert body["items"][0]["filename"] == "from_db_only.mp4"


@pytest.mark.asyncio
async def test_create_camera_with_geo_coordinates(
    client: AsyncClient, company_admin_user: User, test_company
):
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/cameras",
        headers=headers,
        json={
            "name": "Geo Camera",
            "stream_url": "rtsp://192.168.1.200:554/stream1",
            "protocol": "rtsp",
            "company_id": str(test_company.id),
            "latitude": 13.7563,
            "longitude": 100.5018,
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["latitude"] == pytest.approx(13.7563)
    assert data["longitude"] == pytest.approx(100.5018)


@pytest.mark.asyncio
async def test_update_camera_geo_coordinates(
    client: AsyncClient, company_admin_user: User, test_company
):
    headers = get_auth_headers(company_admin_user)
    create = await client.post(
        "/api/v1/cameras",
        headers=headers,
        json={
            "name": "Pin Me",
            "stream_url": "rtsp://192.168.1.201:554/stream1",
            "protocol": "rtsp",
            "company_id": str(test_company.id),
        },
    )
    assert create.status_code == 201
    cam_id = create.json()["id"]

    response = await client.put(
        f"/api/v1/cameras/{cam_id}",
        headers=headers,
        json={"latitude": 13.829, "longitude": 100.555},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["latitude"] == pytest.approx(13.829)
    assert data["longitude"] == pytest.approx(100.555)


@pytest.mark.asyncio
async def test_camera_geo_coordinates_out_of_range(
    client: AsyncClient, company_admin_user: User, test_company
):
    headers = get_auth_headers(company_admin_user)
    response = await client.post(
        "/api/v1/cameras",
        headers=headers,
        json={
            "name": "Bad Geo",
            "stream_url": "rtsp://192.168.1.202:554/stream1",
            "protocol": "rtsp",
            "company_id": str(test_company.id),
            "latitude": 99.0,
            "longitude": 100.0,
        },
    )
    assert response.status_code == 422
