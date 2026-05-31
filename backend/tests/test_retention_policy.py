"""Tests for worker media retention helpers."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event
from app.models.tenant import Company
from worker.retention_policy import purge_orphan_dir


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
