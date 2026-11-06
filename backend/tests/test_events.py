from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event
from app.models.user import User
from app.models.vision import AIModel, Camera, Pipeline
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_list_events_empty(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/events", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data


@pytest.mark.asyncio
async def test_list_events_unauthorized(client: AsyncClient):
    response = await client.get("/api/v1/events")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_event_not_found(client: AsyncClient, company_admin_user: User):
    headers = get_auth_headers(company_admin_user)
    response = await client.get(
        "/api/v1/events/00000000-0000-0000-0000-000000000000", headers=headers
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_list_events_keyword_q(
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
        name="Yolo",
        model_type="yolo",
        file_path="y.pt",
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
    ev = Event(
        pipeline_id=pipe.id,
        camera_id=cam.id,
        company_id=test_company.id,
        event_type="line_cross",
        payload={"note": "golden_ticket_marker"},
        status="pending",
    )
    db_session.add(cam)
    db_session.add(mdl)
    db_session.add(pipe)
    db_session.add(ev)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    r_miss = await client.get(
        "/api/v1/events", headers=headers, params={"q": "no_such_token_xyz"}
    )
    assert r_miss.status_code == 200
    assert r_miss.json()["total"] == 0

    r_type = await client.get(
        "/api/v1/events", headers=headers, params={"q": "line_cross"}
    )
    assert r_type.status_code == 200
    assert r_type.json()["total"] == 1

    r_payload = await client.get(
        "/api/v1/events", headers=headers, params={"q": "golden_ticket"}
    )
    assert r_payload.status_code == 200
    assert r_payload.json()["total"] == 1


@pytest.mark.asyncio
async def test_list_events_enriched_fields(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
):
    snap_dir = tmp_path / "snapshots"
    snap_dir.mkdir()
    monkeypatch.setenv("SNAPSHOTS_DIR", str(snap_dir))

    snap_name = "gate_ev.jpg"
    (snap_dir / snap_name).write_bytes(b"jpeg")
    (snap_dir / "gate_ev_thumb.jpg").write_bytes(b"thumb")

    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        location_id=None,
        name="Main Gate",
        stream_url="rtsp://192.168.0.1/stream",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="Smoke YOLO",
        model_type="yolo",
        file_path="y.pt",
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
    ev = Event(
        pipeline_id=pipe.id,
        camera_id=cam.id,
        company_id=test_company.id,
        event_type="smoke_alarm",
        payload={"detections": [{"label": "smoke"}]},
        snapshot_url=f"/snapshots/{snap_name}",
        status="pending",
    )
    db_session.add(cam)
    db_session.add(mdl)
    db_session.add(pipe)
    db_session.add(ev)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    r = await client.get("/api/v1/events", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["summary"]["total"] >= 1
    assert body["summary"]["pending"] >= 1
    item = body["items"][0]
    assert item["camera_name"] == "Main Gate"
    assert "Main Gate" in item["pipeline_label"]
    assert "Smoke YOLO" in item["pipeline_label"]
    assert item["snapshot_thumbnail_url"] == "/snapshots/gate_ev_thumb.jpg"


@pytest.mark.asyncio
async def test_bulk_delete_events_by_ids(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
):
    import os

    snap_dir = tmp_path / "snapshots"
    clip_dir = tmp_path / "clips"
    snap_dir.mkdir()
    clip_dir.mkdir()
    monkeypatch.setenv("SNAPSHOTS_DIR", str(snap_dir))
    monkeypatch.setenv("CLIPS_DIR", str(clip_dir))

    snap_name = "ev_snap.jpg"
    clip_name = "ev_clip.mp4"
    (snap_dir / snap_name).write_bytes(b"jpeg")
    (clip_dir / clip_name).write_bytes(b"mp4")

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
        name="Yolo",
        model_type="yolo",
        file_path="y.pt",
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
    ev = Event(
        id=uuid4(),
        pipeline_id=pipe.id,
        camera_id=cam.id,
        company_id=test_company.id,
        event_type="smoke_alarm",
        payload={"x": 1},
        status="pending",
        snapshot_url=f"/snapshots/{snap_name}",
        clip_url=f"/clips/{clip_name}",
    )
    db_session.add(cam)
    db_session.add(mdl)
    db_session.add(pipe)
    db_session.add(ev)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    r = await client.post(
        "/api/v1/events/bulk-delete",
        headers=headers,
        json={"event_ids": [str(ev.id)], "delete_media": True},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["deleted"] == 1
    assert body["media_files_removed"] >= 1
    assert not os.path.isfile(snap_dir / snap_name)
    assert not os.path.isfile(clip_dir / clip_name)

    r_list = await client.get("/api/v1/events", headers=headers)
    assert r_list.json()["total"] == 0


@pytest.mark.asyncio
async def test_event_stats_by_camera(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        location_id=None,
        name="Stats Cam",
        stream_url="rtsp://192.168.0.9/stream",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="Yolo",
        model_type="yolo",
        file_path="y.pt",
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
    db_session.add_all([cam, mdl, pipe])
    events = [
        Event(
            pipeline_id=pipe.id,
            camera_id=cam.id,
            company_id=test_company.id,
            event_type="ppe_violation",
            payload=None,
            status="pending",
            severity=sev,
        )
        for sev in ("critical", "warning", "info", "info")
    ]
    db_session.add_all(events)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    r = await client.get("/api/v1/events/stats/by-camera", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["hours"] == 24
    row = next(i for i in body["items"] if i["camera_id"] == str(cam.id))
    assert row["total"] == 4
    assert row["critical"] == 1
    assert row["warning"] == 1
    assert row["info"] == 2
    assert row["pending"] == 4
    assert row["last_event_at"] is not None
