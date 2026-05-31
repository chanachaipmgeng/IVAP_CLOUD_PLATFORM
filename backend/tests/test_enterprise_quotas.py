"""Enterprise P1/P2 — tenant quotas and pipeline run log."""

from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.pipeline_run_log import PipelineRunLog
from app.models.tenant import Company
from app.models.user import User
from app.models.vision import AIModel, Camera, Pipeline
from app.services import company_quota_service
from app.services.pipeline_run_log_service import hash_ai_config
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_company_default_concurrent_pipeline_limit(db_session: AsyncSession, test_company: Company):
    assert test_company.max_concurrent_running_pipelines == 10
    assert test_company.plan_tier == "standard"


@pytest.mark.asyncio
async def test_hash_ai_config_stable():
    cfg = {"target_fps": 12, "bbox_overlay": True}
    assert hash_ai_config(cfg) == hash_ai_config({"bbox_overlay": True, "target_fps": 12})


@pytest.mark.asyncio
async def test_pipeline_quota_blocks_create(db_session: AsyncSession, test_company: Company):
    test_company.max_pipelines = 0
    await db_session.flush()
    with pytest.raises(Exception) as exc:
        await company_quota_service.assert_can_add_pipeline(db_session, test_company.id)
    assert "quota" in str(exc.value.detail).lower()


@pytest.mark.asyncio
async def test_create_pipeline_sets_company_id_and_name(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        name="Quota Cam",
        stream_url="rtsp://x",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="Det",
        model_type="yolov8",
        file_path="/app/models_store/yolov8n.pt",
    )
    db_session.add_all([cam, mdl])
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    resp = await client.post(
        "/api/v1/pipelines",
        headers=headers,
        json={
            "camera_id": str(cam.id),
            "model_id": str(mdl.id),
            "name": "My Pipeline",
            "ai_config": {"target_fps": 12},
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["company_id"] == str(test_company.id)
    assert body["name"] == "My Pipeline"
    assert body["config_hash"] is not None


@pytest.mark.asyncio
async def test_start_pipeline_writes_run_log(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        name="Run Cam",
        stream_url="rtsp://x",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="Det2",
        model_type="yolov8",
        file_path="/app/models_store/yolov8n.pt",
    )
    pipe = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        name="Run Pipe",
        camera_id=cam.id,
        model_id=mdl.id,
        ai_config={"target_fps": 12, "bbox_overlay": True},
        status="stopped",
        is_active=False,
    )
    db_session.add_all([cam, mdl, pipe])
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    resp = await client.post(f"/api/v1/pipelines/{pipe.id}/start", headers=headers)
    assert resp.status_code == 200

    from sqlalchemy import select

    logs = list(
        (
            await db_session.execute(
                select(PipelineRunLog).where(PipelineRunLog.pipeline_id == pipe.id)
            )
        ).scalars().all()
    )
    assert len(logs) >= 1
    assert logs[0].action == "start"

    log_resp = await client.get(f"/api/v1/pipelines/{pipe.id}/run-log", headers=headers)
    assert log_resp.status_code == 200
    assert len(log_resp.json()) >= 1
