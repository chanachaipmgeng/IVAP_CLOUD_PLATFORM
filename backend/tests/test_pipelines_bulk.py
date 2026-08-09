"""Bulk + duplicate pipeline endpoints."""

from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.vision import AIModel, Camera, Pipeline
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_duplicate_pipeline_copies_config(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        location_id=None,
        name="Dup Cam",
        stream_url="rtsp://dup/stream",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="Dup Model",
        model_type="yolov8",
        file_path="/tmp/dup.pt",
        version="1",
        config=None,
    )
    ai_cfg = {"target_fps": 10, "roi_rect": {"x": 0.1, "y": 0.2, "w": 0.5, "h": 0.4}}
    source = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=mdl.id,
        ai_config=ai_cfg,
        status="running",
        is_active=True,
    )
    db_session.add(cam)
    db_session.add(mdl)
    db_session.add(source)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    r = await client.post(f"/api/v1/pipelines/{source.id}/duplicate", headers=headers)
    assert r.status_code == 201
    body = r.json()
    assert body["id"] != str(source.id)
    assert body["camera_id"] == str(cam.id)
    assert body["model_id"] == str(mdl.id)
    assert body["status"] == "stopped"
    assert body["ai_config"] == {**ai_cfg, "bbox_overlay": True}

    listed = await client.get("/api/v1/pipelines", headers=headers)
    assert listed.json()["total"] == 2


@pytest.mark.asyncio
async def test_bulk_stop_pipelines(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        location_id=None,
        name="Bulk Cam",
        stream_url="rtsp://bulk/stream",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="Bulk Model",
        model_type="yolov8",
        file_path="/tmp/bulk.pt",
        version="1",
        config=None,
    )
    p1 = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=mdl.id,
        ai_config=None,
        status="running",
        is_active=True,
    )
    p2 = Pipeline(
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
    db_session.add(p1)
    db_session.add(p2)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    r = await client.post(
        "/api/v1/pipelines/bulk-stop",
        headers=headers,
        json={"pipeline_ids": [str(p1.id), str(p2.id)]},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] == 1
    assert body["failed"] == 1
    assert len(body["errors"]) == 1

    await db_session.refresh(p1)
    # API only marks ``stopping``; the worker confirms ``stopped`` in its finally block.
    assert p1.status == "stopping"
    assert p1.is_active is False
