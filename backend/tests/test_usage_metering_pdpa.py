"""Usage metering (fake clock) + PDPA erasure/export Phase 2."""

from __future__ import annotations

import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.governance import DataExportJob
from app.models.tenant import Company
from app.models.user import User
from app.models.vision import AIModel, Camera, Pipeline
from app.services import company_quota_service, erasure_service, usage_metering_service
from app.services.data_export_runner import run_export_job
from tests.conftest import get_auth_headers


def _clock(y: int, m: int, d: int, h: int = 12) -> datetime:
    return datetime(y, m, d, h, 0, 0, tzinfo=UTC)


@pytest.mark.asyncio
async def test_record_events_and_month_totals_with_fake_clock(
    db_session: AsyncSession, test_company: Company
):
    clock = lambda: _clock(2026, 3, 15)  # noqa: E731
    await usage_metering_service.record_events(
        db_session, test_company.id, 3, clock=clock
    )
    await usage_metering_service.record_camera_hours(
        db_session, test_company.id, 2.5, clock=clock
    )
    totals = await usage_metering_service.get_month_totals(
        db_session, test_company.id, clock=clock
    )
    assert totals["events_month"] == 3
    assert totals["inference_month"] == 3
    assert totals["camera_hours_month"] == pytest.approx(2.5)
    assert totals["period_start"] == "2026-03-01"


@pytest.mark.asyncio
async def test_hard_quota_blocks_pipeline_start(
    db_session: AsyncSession, test_company: Company
):
    clock = lambda: _clock(2026, 4, 10)  # noqa: E731
    await usage_metering_service.set_usage_quotas(
        db_session,
        test_company.id,
        {"soft": {"events_month": 5}, "hard": {"events_month": 10}},
    )
    await usage_metering_service.record_events(
        db_session, test_company.id, 10, clock=clock
    )
    verdict = await usage_metering_service.check_usage_quotas(
        db_session, test_company.id, clock=clock
    )
    assert verdict.allowed is False
    assert "events_month" in verdict.hard_exceeded
    assert "events_month" in verdict.soft_exceeded

    with pytest.raises(Exception) as exc:
        await usage_metering_service.assert_usage_quota_allows(
            db_session, test_company.id, clock=clock
        )
    assert "hard quota" in str(exc.value.detail).lower()


@pytest.mark.asyncio
async def test_soft_quota_allows_but_flags(
    db_session: AsyncSession, test_company: Company
):
    clock = lambda: _clock(2026, 5, 1)  # noqa: E731
    await usage_metering_service.set_usage_quotas(
        db_session,
        test_company.id,
        {"soft": {"camera_hours_month": 1}, "hard": {"camera_hours_month": 100}},
    )
    await usage_metering_service.record_camera_hours(
        db_session, test_company.id, 1.5, clock=clock
    )
    verdict = await usage_metering_service.assert_usage_quota_allows(
        db_session, test_company.id, clock=clock
    )
    assert verdict.allowed is True
    assert "camera_hours_month" in verdict.soft_exceeded


@pytest.mark.asyncio
async def test_sample_running_camera_hours(
    db_session: AsyncSession, test_company: Company
):
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        name="Meter Cam",
        stream_url="rtsp://x",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="Meter Model",
        model_type="yolov8",
        file_path="/app/models_store/yolov8n.pt",
    )
    db_session.add_all([cam, mdl])
    await db_session.flush()
    pipe = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=mdl.id,
        name="Meter Pipe",
        status="running",
        ai_config={},
    )
    db_session.add(pipe)
    await db_session.flush()

    clock = lambda: _clock(2026, 6, 1)  # noqa: E731
    touched = await usage_metering_service.sample_running_camera_hours(
        db_session, interval_seconds=3600, clock=clock
    )
    assert touched == 1
    totals = await usage_metering_service.get_month_totals(
        db_session, test_company.id, clock=clock
    )
    assert totals["camera_hours_month"] == pytest.approx(1.0)


@pytest.mark.asyncio
async def test_assert_can_start_pipeline_respects_usage_hard_quota(
    db_session: AsyncSession, test_company: Company
):
    await usage_metering_service.record_events(db_session, test_company.id, 2)
    totals = await usage_metering_service.get_month_totals(db_session, test_company.id)
    await usage_metering_service.set_usage_quotas(
        db_session,
        test_company.id,
        {"hard": {"events_month": int(totals["events_month"])}},
    )
    with pytest.raises(Exception) as exc:
        await company_quota_service.assert_can_start_pipeline(
            db_session, test_company.id
        )
    assert "quota" in str(exc.value.detail).lower()


@pytest.mark.asyncio
async def test_superadmin_set_quotas_and_metering_api(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    superadmin_user: User,
):
    headers = get_auth_headers(superadmin_user)
    resp = await client.put(
        f"/api/v1/superadmin/companies/{test_company.id}/usage-quotas",
        headers=headers,
        json={
            "soft": {"events_month": 100},
            "hard": {"events_month": 200, "camera_hours_month": 500},
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["usage_quotas"]["hard"]["events_month"] == 200

    await usage_metering_service.record_events(db_session, test_company.id, 4)
    await db_session.commit()

    meter = await client.get(
        f"/api/v1/superadmin/companies/{test_company.id}/metering",
        headers=headers,
    )
    assert meter.status_code == 200
    m = meter.json()
    assert m["month_totals"]["events_month"] >= 4
    assert m["allowed"] is True

    dash = await client.get(
        f"/api/v1/superadmin/companies/{test_company.id}/quota-dashboard",
        headers=headers,
    )
    assert dash.status_code == 200
    assert dash.json()["metrics"]


@pytest.mark.asyncio
async def test_tenant_usage_dashboard(
    client: AsyncClient,
    company_admin_user: User,
):
    headers = get_auth_headers(company_admin_user)
    resp = await client.get("/api/v1/enterprise/usage/dashboard", headers=headers)
    assert resp.status_code == 200
    assert "metrics" in resp.json()
    assert "allowed" in resp.json()


@pytest.mark.asyncio
async def test_pdpa_full_export_zip(
    db_session: AsyncSession,
    test_company: Company,
    company_admin_user: User,
    tmp_path: Path,
    monkeypatch,
):
    monkeypatch.setenv("EXPORTS_DIR", str(tmp_path))
    job = DataExportJob(
        id=uuid4(),
        company_id=test_company.id,
        requested_by_user_id=company_admin_user.id,
        export_type="pdpa_full",
        status="running",
        filter={"subject_user_id": str(company_admin_user.id)},
    )
    db_session.add(job)
    await db_session.flush()

    file_path = await run_export_job(db_session, job)
    assert file_path.endswith(".zip")
    disk = tmp_path / str(test_company.id) / f"{job.id}.zip"
    assert disk.is_file()
    with zipfile.ZipFile(disk, "r") as zf:
        names = set(zf.namelist())
        assert "manifest.json" in names
        assert "company.json" in names
        assert "users.json" in names
        users = json.loads(zf.read("users.json"))
        assert len(users) == 1
        assert users[0]["id"] == str(company_admin_user.id)


@pytest.mark.asyncio
async def test_erasure_request_approve_execute_user(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    company_admin_user: User,
    normal_user: User,
):
    headers = get_auth_headers(company_admin_user)
    create = await client.post(
        "/api/v1/enterprise/erasure-requests",
        headers=headers,
        json={
            "scope": "user",
            "subject_user_id": str(normal_user.id),
            "reason": "DSR erasure test",
        },
    )
    assert create.status_code == 201
    req_id = create.json()["id"]
    assert create.json()["status"] == "pending"

    approve = await client.post(
        f"/api/v1/enterprise/erasure-requests/{req_id}/approve",
        headers=headers,
    )
    assert approve.status_code == 200
    assert approve.json()["status"] == "approved"

    execute = await client.post(
        f"/api/v1/enterprise/erasure-requests/{req_id}/execute",
        headers=headers,
    )
    assert execute.status_code == 200
    body = execute.json()
    assert body["status"] == "completed"
    assert body["evidence"]["face_embedding_cleared"] is False
    assert body["evidence"]["deactivated"] is True

    await db_session.refresh(normal_user)
    assert normal_user.is_active is False
    assert normal_user.full_name == "ERASED"
    assert normal_user.email.startswith("erased-")


@pytest.mark.asyncio
async def test_erasure_execute_company_media_only(
    db_session: AsyncSession,
    test_company: Company,
    company_admin_user: User,
    tmp_path: Path,
    monkeypatch,
):
    monkeypatch.setenv("SNAPSHOTS_DIR", str(tmp_path / "snapshots"))
    monkeypatch.setenv("CLIPS_DIR", str(tmp_path / "clips"))
    monkeypatch.setenv("CAMERA_STREAMS_DIR", str(tmp_path / "streams"))
    monkeypatch.setenv("EXPORTS_DIR", str(tmp_path / "exports"))
    (tmp_path / "snapshots").mkdir()
    (tmp_path / "clips").mkdir()
    (tmp_path / "streams").mkdir()
    (tmp_path / "exports").mkdir()

    row = await erasure_service.create_erasure_request(
        db_session,
        company_id=test_company.id,
        requested_by=company_admin_user,
        scope="company",
        reason="offboard media",
    )
    await erasure_service.approve_erasure_request(
        db_session, row.id, test_company.id, approver=company_admin_user
    )
    done = await erasure_service.execute_erasure_request(
        db_session,
        row.id,
        test_company.id,
        actor=company_admin_user,
        redis=None,
    )
    assert done.status == "completed"
    assert done.evidence["scope"] == "company"
    assert "media_purge" in done.evidence
    assert "Media-only" in done.evidence["note"]
