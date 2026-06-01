"""Tests for worker media retention helpers."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event
from app.models.governance import DataExportJob
from app.models.tenant import Company
from worker.retention_policy import (
    purge_orphan_exports,
    purge_orphan_dir,
    purge_playground_tree,
)


@pytest.mark.asyncio
async def test_purge_orphan_dir_deletes_old_unreferenced(tmp_path):
    snap_dir = tmp_path / "snapshots"
    snap_dir.mkdir()
    old = snap_dir / "orphan_old.jpg"
    old.write_bytes(b"x")
    old_mtime = (datetime.now(timezone.utc) - timedelta(days=40)).timestamp()
    os.utime(old, (old_mtime, old_mtime))

    keep = snap_dir / "still_used.jpg"
    keep.write_bytes(b"y")

    recent = snap_dir / "recent_orphan.jpg"
    recent.write_bytes(b"z")

    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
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
        created_at=datetime.now(timezone.utc) - timedelta(days=45),
    )
    db_session.add(evt)
    await db_session.commit()

    from worker.retention_policy import _expire_event_media

    stripped_snaps, stripped_clips = await _expire_event_media(
        db_session,
        test_company.id,
        datetime.now(timezone.utc),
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
    old_mtime = (datetime.now(timezone.utc) - timedelta(days=10)).timestamp()
    os.utime(old_pending, (old_mtime, old_mtime))

    recent = playground / "pg_recent.jpg"
    recent.write_bytes(b"jpg")

    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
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
    old_mtime = (datetime.now(timezone.utc) - timedelta(days=40)).timestamp()
    os.utime(orphan, (old_mtime, old_mtime))

    keep = company_dir / "keep.json"
    keep.write_bytes(b"{}")
    os.utime(keep, (old_mtime, old_mtime))

    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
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
        created_at=datetime.now(timezone.utc) - timedelta(days=45),
    )
    db_session.add(job)
    await db_session.commit()

    from worker.retention_policy import _expire_export_jobs

    cleared = await _expire_export_jobs(
        db_session,
        test_company.id,
        datetime.now(timezone.utc),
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
    old_mtime = (datetime.now(timezone.utc) - timedelta(days=100)).timestamp()
    os.utime(orphan, (old_mtime, old_mtime))

    keep = company_dir / "cam-live.mp4"
    keep.write_bytes(b"live")
    os.utime(keep, (old_mtime, old_mtime))

    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    from worker.retention_policy import purge_orphan_camera_streams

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
    from worker.retention_policy import floor_plan_filename, purge_orphan_dir

    assert floor_plan_filename("/floor-plans/plan_a.jpg") == "plan_a.jpg"
    assert floor_plan_filename("/snapshots/x.jpg") is None

    plans = tmp_path / "floor_plans"
    plans.mkdir()
    old = plans / "orphan.png"
    old.write_bytes(b"png")
    old_mtime = (datetime.now(timezone.utc) - timedelta(days=400)).timestamp()
    os.utime(old, (old_mtime, old_mtime))
    keep = plans / "active.png"
    keep.write_bytes(b"keep")
    os.utime(keep, (old_mtime, old_mtime))

    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    deleted = purge_orphan_dir(str(plans), {"active.png"}, cutoff)
    assert deleted == 1
    assert not old.exists()
    assert keep.exists()
