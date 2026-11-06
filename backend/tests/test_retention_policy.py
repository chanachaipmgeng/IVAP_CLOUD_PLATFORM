"""Tests for worker media retention helpers."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event
from app.models.governance import DataExportJob
from app.models.tenant import Company
from app.services.retention_policy import (
    purge_orphan_dir,
    purge_orphan_exports,
    purge_playground_tree,
)


@pytest.mark.asyncio
async def test_purge_orphan_dir_deletes_old_unreferenced(tmp_path):
    snap_dir = tmp_path / "snapshots"
    snap_dir.mkdir()
    old = snap_dir / "orphan_old.jpg"
    old.write_bytes(b"x")
    old_mtime = (datetime.now(UTC) - timedelta(days=40)).timestamp()
    os.utime(old, (old_mtime, old_mtime))

    keep = snap_dir / "still_used.jpg"
    keep.write_bytes(b"y")

    recent = snap_dir / "recent_orphan.jpg"
    recent.write_bytes(b"z")

    cutoff = datetime.now(UTC) - timedelta(days=30)
    deleted = purge_orphan_dir(str(snap_dir), {"still_used.jpg"}, cutoff)
    assert deleted == 1
    assert not old.exists()
    assert keep.exists()
    assert recent.exists()


@pytest.mark.asyncio
async def test_expire_event_media_strips_snapshot_url(
    db_session: AsyncSession,
    test_company: Company,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
):
    snap_dir = tmp_path / "snapshots"
    snap_dir.mkdir()
    monkeypatch.setenv("SNAPSHOTS_DIR", str(snap_dir))

    fname = "evt_test.jpg"
    snap_path = snap_dir / fname
    snap_path.write_bytes(b"img")
    thumb_path = snap_dir / "evt_test_thumb.jpg"
    thumb_path.write_bytes(b"thumb")

    evt = Event(
        id=uuid4(),
        pipeline_id=uuid4(),
        company_id=test_company.id,
        event_type="yolov8_detection",
        status="pending",
        snapshot_url=f"/snapshots/{fname}",
        created_at=datetime.now(UTC) - timedelta(days=45),
    )
    db_session.add(evt)
    await db_session.commit()

    from app.services.retention_policy import _expire_event_media

    stripped_snaps, stripped_clips = await _expire_event_media(
        db_session,
        test_company.id,
        datetime.now(UTC),
        global_default=30,
    )
    await db_session.commit()
    await db_session.refresh(evt)

    assert stripped_snaps == 1
    assert stripped_clips == 0
    assert evt.snapshot_url is None
    assert not snap_path.exists()
    assert not thumb_path.exists()


@pytest.mark.asyncio
async def test_purge_playground_tree_deletes_old_files(tmp_path):
    playground = tmp_path / "playground"
    pending = playground / "pending"
    pending.mkdir(parents=True)
    old_pending = pending / "job_old.bin"
    old_pending.write_bytes(b"pending")
    old_mtime = (datetime.now(UTC) - timedelta(days=10)).timestamp()
    os.utime(old_pending, (old_mtime, old_mtime))

    recent = playground / "pg_recent.jpg"
    recent.write_bytes(b"jpg")

    cutoff = datetime.now(UTC) - timedelta(days=7)
    deleted = purge_playground_tree(str(playground), cutoff)
    assert deleted == 1
    assert not old_pending.exists()
    assert recent.exists()


@pytest.mark.asyncio
async def test_purge_orphan_exports_respects_referenced(tmp_path):
    exports = tmp_path / "exports"
    company_dir = exports / "company-a"
    company_dir.mkdir(parents=True)
    orphan = company_dir / "old.zip"
    orphan.write_bytes(b"zip")
    old_mtime = (datetime.now(UTC) - timedelta(days=40)).timestamp()
    os.utime(orphan, (old_mtime, old_mtime))

    keep = company_dir / "keep.json"
    keep.write_bytes(b"{}")
    os.utime(keep, (old_mtime, old_mtime))

    cutoff = datetime.now(UTC) - timedelta(days=30)
    deleted = purge_orphan_exports(
        str(exports),
        {"company-a/keep.json"},
        cutoff,
    )
    assert deleted == 1
    assert not orphan.exists()
    assert keep.exists()


@pytest.mark.asyncio
async def test_expire_export_jobs_clears_file_path(
    db_session: AsyncSession,
    test_company: Company,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
):
    exports = tmp_path / "exports"
    company_dir = exports / str(test_company.id)
    company_dir.mkdir(parents=True)
    monkeypatch.setenv("EXPORTS_DIR", str(exports))

    job_id = uuid4()
    filename = f"{job_id}.json"
    disk_path = company_dir / filename
    disk_path.write_text("[]", encoding="utf-8")

    job = DataExportJob(
        id=job_id,
        company_id=test_company.id,
        export_type="events",
        status="completed",
        file_path=f"/exports/{test_company.id}/{filename}",
        created_at=datetime.now(UTC) - timedelta(days=45),
    )
    db_session.add(job)
    await db_session.commit()

    from app.services.retention_policy import _expire_export_jobs

    cleared = await _expire_export_jobs(
        db_session,
        test_company.id,
        datetime.now(UTC),
        global_default=30,
    )
    await db_session.commit()
    await db_session.refresh(job)

    assert cleared == 1
    assert job.file_path is None
    assert not disk_path.exists()


@pytest.mark.asyncio
async def test_purge_orphan_camera_streams_respects_referenced(tmp_path):
    streams = tmp_path / "camera_streams"
    company_dir = streams / "company-a"
    company_dir.mkdir(parents=True)
    orphan = company_dir / "cam-old.mp4"
    orphan.write_bytes(b"vod")
    old_mtime = (datetime.now(UTC) - timedelta(days=100)).timestamp()
    os.utime(orphan, (old_mtime, old_mtime))

    keep = company_dir / "cam-live.mp4"
    keep.write_bytes(b"live")
    os.utime(keep, (old_mtime, old_mtime))

    cutoff = datetime.now(UTC) - timedelta(days=30)
    from app.services.retention_policy import purge_orphan_camera_streams

    deleted = purge_orphan_camera_streams(
        str(streams),
        {"company-a/cam-live.mp4"},
        cutoff,
    )
    assert deleted == 1
    assert not orphan.exists()
    assert keep.exists()


@pytest.mark.asyncio
async def test_floor_plan_filename_and_orphan_purge(tmp_path):
    from app.services.retention_policy import floor_plan_filename, purge_orphan_dir

    assert floor_plan_filename("/floor-plans/plan_a.jpg") == "plan_a.jpg"
    assert floor_plan_filename("/snapshots/x.jpg") is None

    plans = tmp_path / "floor_plans"
    plans.mkdir()
    old = plans / "orphan.png"
    old.write_bytes(b"png")
    old_mtime = (datetime.now(UTC) - timedelta(days=400)).timestamp()
    os.utime(old, (old_mtime, old_mtime))
    keep = plans / "active.png"
    keep.write_bytes(b"keep")
    os.utime(keep, (old_mtime, old_mtime))

    cutoff = datetime.now(UTC) - timedelta(days=30)
    deleted = purge_orphan_dir(str(plans), {"active.png"}, cutoff)
    assert deleted == 1
    assert not old.exists()
    assert keep.exists()


@pytest.mark.asyncio
async def test_camera_preview_filename_and_orphan_purge(tmp_path):
    from app.services.retention_policy import camera_preview_filename, purge_orphan_dir

    assert camera_preview_filename("/camera-previews/cam_a.jpg") == "cam_a.jpg"
    assert camera_preview_filename("/snapshots/x.jpg") is None
    assert camera_preview_filename("/camera-previews/../evil.jpg") is None

    previews = tmp_path / "camera_previews"
    previews.mkdir()
    old = previews / "orphan.jpg"
    old.write_bytes(b"jpg")
    old_mtime = (datetime.now(UTC) - timedelta(days=400)).timestamp()
    os.utime(old, (old_mtime, old_mtime))
    keep = previews / "active.jpg"
    keep.write_bytes(b"keep")
    os.utime(keep, (old_mtime, old_mtime))

    cutoff = datetime.now(UTC) - timedelta(days=30)
    deleted = purge_orphan_dir(str(previews), {"active.jpg"}, cutoff)
    assert deleted == 1
    assert not old.exists()
    assert keep.exists()


# ── End-to-end _run_cleanup: per-tenant override + audit trail ──
# (Consolidated 2026-07-20 from the retired test_retention_cleanup.py — this is
# the single retention enforcer now, started by the API leader supervisor.)

from sqlalchemy import select

from app.models.audit_log import AuditLog
from app.models.setting import CompanySetting
from app.models.vision import AIModel, Camera, Pipeline
from app.services.retention_policy import run_retention_cleanup


async def _seed_company(db, name: str, retention_policy: dict | None = None):
    company = Company(
        id=uuid4(),
        name=name,
        slug=f"{name.lower().replace(' ', '-')}-{uuid4().hex[:6]}",
    )
    db.add(company)
    await db.flush()
    if retention_policy is not None:
        db.add(
            CompanySetting(
                id=uuid4(), company_id=company.id, retention_policy=retention_policy
            )
        )
    camera = Camera(
        id=uuid4(),
        company_id=company.id,
        name=f"{name} cam",
        stream_url="rtsp://x",
        protocol="rtsp",
    )
    model = AIModel(
        id=uuid4(), company_id=company.id, name=f"{name} model", model_type="yolo"
    )
    db.add_all([camera, model])
    await db.flush()
    pipeline = Pipeline(
        id=uuid4(), company_id=company.id, camera_id=camera.id, model_id=model.id
    )
    db.add(pipeline)
    await db.flush()
    return company, pipeline, camera


def _event(company, pipeline, camera, *, age_days: int) -> Event:
    return Event(
        id=uuid4(),
        company_id=company.id,
        pipeline_id=pipeline.id,
        camera_id=camera.id,
        event_type="ppe_violation",
        created_at=datetime.now(UTC) - timedelta(days=age_days),
    )


@pytest.mark.asyncio
async def test_run_cleanup_deletes_old_events_and_audits(db_session: AsyncSession):
    company, pipeline, camera = await _seed_company(db_session, "Retn E2E")
    old_evt = _event(company, pipeline, camera, age_days=400)
    fresh_evt = _event(company, pipeline, camera, age_days=1)
    db_session.add_all([old_evt, fresh_evt])
    await db_session.commit()

    # global default 90d → the 400-day event goes, the 1-day one stays.
    await run_retention_cleanup(db_session, 90)

    remaining = (await db_session.execute(select(Event.id))).scalars().all()
    assert remaining == [fresh_evt.id]

    audits = (
        (
            await db_session.execute(
                select(AuditLog).where(AuditLog.action == "retention.cleanup")
            )
        )
        .scalars()
        .all()
    )
    assert len(audits) == 1
    assert audits[0].company_id == company.id
    assert audits[0].detail["events_deleted"] == 1


@pytest.mark.asyncio
async def test_run_cleanup_per_tenant_override_isolation(db_session: AsyncSession):
    a, pipe_a, cam_a = await _seed_company(
        db_session, "Short Retn", retention_policy={"events_days": 30}
    )
    b, pipe_b, cam_b = await _seed_company(
        db_session, "Long Retn", retention_policy={"events_days": 3650}
    )

    ev_a = _event(a, pipe_a, cam_a, age_days=60)
    ev_b = _event(b, pipe_b, cam_b, age_days=60)
    db_session.add_all([ev_a, ev_b])
    await db_session.commit()

    await run_retention_cleanup(db_session, 365)

    remaining = (await db_session.execute(select(Event.id))).scalars().all()
    assert remaining == [ev_b.id]  # A purged (30d), B kept (3650d)


@pytest.mark.asyncio
async def test_run_cleanup_no_audit_when_nothing_deleted(db_session: AsyncSession):
    company, pipeline, camera = await _seed_company(db_session, "Nothing Old")
    db_session.add(_event(company, pipeline, camera, age_days=1))
    await db_session.commit()

    await run_retention_cleanup(db_session, 90)

    audits = (
        (
            await db_session.execute(
                select(AuditLog).where(AuditLog.action == "retention.cleanup")
            )
        )
        .scalars()
        .all()
    )
    assert audits == []
