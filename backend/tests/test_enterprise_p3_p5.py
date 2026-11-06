"""Enterprise P3–P5 — camera ops, event traceability, governance."""

import json
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Company
from app.models.user import User
from app.models.vision import AIModel, Camera, Pipeline
from app.services import rbac_service, saved_view_service, stream_credential_service
from app.utils.credential_crypto import decrypt_credentials, encrypt_credentials
from tests.conftest import get_auth_headers


def test_credential_crypto_roundtrip():
    payload = {"username": "admin", "password": "s3cret!"}
    blob = encrypt_credentials(payload)
    assert decrypt_credentials(blob) == payload


@pytest.mark.asyncio
async def test_rbac_seed_creates_roles(db_session: AsyncSession, test_company: Company):
    await rbac_service.ensure_system_roles(db_session, test_company.id)
    await db_session.commit()
    from sqlalchemy import select

    from app.models.governance import Role

    result = await db_session.execute(
        select(Role).where(Role.company_id == test_company.id)
    )
    codes = {r.code for r in result.scalars().all()}
    assert "company_admin" in codes
    assert "user" in codes


@pytest.mark.asyncio
async def test_saved_view_crud(
    db_session: AsyncSession, test_company: Company, company_admin_user: User
):
    view = await saved_view_service.create_saved_view(
        db_session,
        company_id=test_company.id,
        user_id=company_admin_user.id,
        page_key="events",
        name="Pending only",
        filters={"status": "pending"},
    )
    await db_session.commit()
    rows = await saved_view_service.list_saved_views(
        db_session, test_company.id, company_admin_user.id, page_key="events"
    )
    assert any(r.id == view.id for r in rows)
    await saved_view_service.delete_saved_view(
        db_session, view.id, test_company.id, company_admin_user.id
    )
    await db_session.commit()


@pytest.mark.asyncio
async def test_ping_persists_connectivity(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    company_admin_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        name="Ping Cam",
        stream_url="rtsp://example/stream",
        protocol="rtsp",
    )
    db_session.add(cam)
    await db_session.commit()

    async def _fake_ping(*_args, **_kwargs):
        return {"online": True, "latency_ms": 42, "check": "mock"}

    monkeypatch.setattr(
        "app.utils.stream_ping.check_stream_reachability",
        _fake_ping,
    )

    headers = get_auth_headers(company_admin_user)
    resp = await client.get(f"/api/v1/cameras/{cam.id}/ping", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["online"] is True

    await db_session.refresh(cam)
    assert cam.connectivity_status == "online"
    assert cam.last_ping_latency_ms == 42
    assert cam.last_ping_at is not None


@pytest.mark.asyncio
async def test_stream_credentials_api(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    company_admin_user: User,
):
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        name="Cred Cam",
        stream_url="rtsp://example/stream",
        protocol="rtsp",
    )
    db_session.add(cam)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    put = await client.put(
        f"/api/v1/cameras/{cam.id}/stream-credentials",
        headers=headers,
        json={"username": "cctv", "password": "pass123"},
    )
    assert put.status_code == 200
    assert put.json()["configured"] is True

    get = await client.get(
        f"/api/v1/cameras/{cam.id}/stream-credentials",
        headers=headers,
    )
    assert get.status_code == 200
    assert get.json()["configured"] is True


@pytest.mark.asyncio
async def test_create_export_job_api(
    client: AsyncClient,
    company_admin_user: User,
):
    headers = get_auth_headers(company_admin_user)
    resp = await client.post(
        "/api/v1/enterprise/export-jobs",
        headers=headers,
        json={"export_type": "events", "filter": {"status": "pending"}},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["export_type"] == "events"
    assert body["status"] == "pending"


@pytest.mark.asyncio
async def test_start_pipeline_merges_stream_credentials(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    company_admin_user: User,
):
    """Worker task should receive URL with stored credentials merged."""
    from tests import conftest as conf

    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        name="Cred Pipeline Cam",
        stream_url="rtsp://192.168.0.10:554/stream",
        protocol="rtsp",
    )
    model = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="Test YOLO",
        model_type="yolov8",
        file_path="/app/models_store/yolov8n.pt",
        version="1.0",
        config=None,
    )
    db_session.add_all([cam, model])
    await db_session.flush()

    await stream_credential_service.upsert_stream_credentials(
        db_session,
        cam,
        username="cctv",
        password="pass123",
    )

    pipe = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=model.id,
        ai_config={"models": []},
        status="stopped",
        is_active=False,
    )
    db_session.add(pipe)
    await db_session.commit()

    conf._fake_redis._data.pop("ai_vision:task_queue", None)

    headers = get_auth_headers(company_admin_user)
    resp = await client.post(f"/api/v1/pipelines/{pipe.id}/start", headers=headers)
    assert resp.status_code == 200

    q = conf._fake_redis._data.get("ai_vision:task_queue", [])
    assert q
    raw = q[-1]
    if isinstance(raw, bytes):
        raw = raw.decode()
    payload = json.loads(raw)
    assert payload["camera_stream_url"] == "rtsp://cctv:pass123@192.168.0.10:554/stream"
