"""Per-tenant retention cleanup: event deletion, media unlink, policy override."""

import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.models.audit_log import AuditLog
from app.models.event import Event
from app.models.setting import CompanySetting
from app.models.tenant import Company
from app.models.vision import AIModel, Camera, Pipeline
from app.services.retention_cleanup import run_retention_pass
from app.utils.runtime_paths import media_directories


async def _seed_company(db, name: str, retention_policy: dict | None = None):
    company = Company(id=uuid4(), name=name, slug=name.lower().replace(" ", "-"))
    db.add(company)
    await db.flush()
    if retention_policy is not None:
        db.add(CompanySetting(id=uuid4(), company_id=company.id, retention_policy=retention_policy))
    camera = Camera(
        id=uuid4(), company_id=company.id, name=f"{name} cam",
        stream_url="rtsp://x", protocol="rtsp",
    )
    model = AIModel(id=uuid4(), company_id=company.id, name=f"{name} model", model_type="yolo")
    db.add_all([camera, model])
    await db.flush()
    pipeline = Pipeline(id=uuid4(), company_id=company.id, camera_id=camera.id, model_id=model.id)
    db.add(pipeline)
    await db.flush()
    return company, pipeline, camera


def _make_media_file(kind: str) -> str:
    """Create a real file under the media root; return its public URL."""
    fname = f"retention-test-{uuid4().hex}.jpg"
    path = os.path.join(media_directories()[kind], fname)
    with open(path, "wb") as f:
        f.write(b"\xff\xd8\xff\xd9")
    return f"/{kind}/{fname}", path


def _event(company, pipeline, camera, *, age_days: int, snapshot=None, clip=None) -> Event:
    return Event(
        id=uuid4(),
        company_id=company.id,
        pipeline_id=pipeline.id,
        camera_id=camera.id,
        event_type="ppe_violation",
        snapshot_url=snapshot,
        clip_url=clip,
        created_at=datetime.now(timezone.utc) - timedelta(days=age_days),
    )


@pytest.mark.asyncio
async def test_retention_deletes_old_events_and_media(db_session):
    company, pipeline, camera = await _seed_company(db_session, "Retn Corp")

    old_snap_url, old_snap_path = _make_media_file("snapshots")
    old_clip_url, old_clip_path = _make_media_file("clips")
    fresh_snap_url, fresh_snap_path = _make_media_file("snapshots")

    old_event = _event(company, pipeline, camera, age_days=400, snapshot=old_snap_url, clip=old_clip_url)
    fresh_event = _event(company, pipeline, camera, age_days=1, snapshot=fresh_snap_url)
    db_session.add_all([old_event, fresh_event])
    await db_session.commit()

    summary = await run_retention_pass(db_session)

    stats = summary[str(company.id)]
    assert stats["events_deleted"] == 1
    assert stats["media_files_deleted"] == 2
    assert not os.path.exists(old_snap_path)
    assert not os.path.exists(old_clip_path)
    assert os.path.exists(fresh_snap_path)

    remaining = (await db_session.execute(select(Event.id))).scalars().all()
    assert remaining == [fresh_event.id]

    audit = (
        await db_session.execute(
            select(AuditLog).where(AuditLog.action == "retention.cleanup")
        )
    ).scalars().all()
    assert len(audit) == 1
    assert audit[0].company_id == company.id


@pytest.mark.asyncio
async def test_media_purged_before_event_rows(db_session):
    """Snapshots vanish at snapshots_days while the event row survives until
    events_days — the PDPA-sensitive image goes first."""
    company, pipeline, camera = await _seed_company(
        db_session, "Media First",
        retention_policy={"events_days": 365, "snapshots_days": 30, "clips_days": 30},
    )
    snap_url, snap_path = _make_media_file("snapshots")
    ev = _event(company, pipeline, camera, age_days=60, snapshot=snap_url)
    db_session.add(ev)
    await db_session.commit()

    summary = await run_retention_pass(db_session)

    assert summary[str(company.id)]["media_files_deleted"] == 1
    assert summary[str(company.id)]["events_deleted"] == 0
    assert not os.path.exists(snap_path)
    row = (await db_session.execute(select(Event).where(Event.id == ev.id))).scalar_one()
    assert row.snapshot_url is None


@pytest.mark.asyncio
async def test_per_tenant_override_and_isolation(db_session):
    """Company A keeps 30-day retention, company B the 365-day default — the
    same-aged event dies for A and survives for B."""
    a, pipe_a, cam_a = await _seed_company(
        db_session, "Short Retn", retention_policy={"events_days": 30}
    )
    b, pipe_b, cam_b = await _seed_company(db_session, "Long Retn")

    ev_a = _event(a, pipe_a, cam_a, age_days=60)
    ev_b = _event(b, pipe_b, cam_b, age_days=60)
    db_session.add_all([ev_a, ev_b])
    await db_session.commit()

    summary = await run_retention_pass(db_session)

    assert summary[str(a.id)]["events_deleted"] == 1
    assert str(b.id) not in summary
    remaining = (await db_session.execute(select(Event.id))).scalars().all()
    assert remaining == [ev_b.id]


@pytest.mark.asyncio
async def test_zero_default_disables_cleanup(db_session, monkeypatch):
    """Deploy-level defaults of 0 mean "keep forever" for tenants without an
    explicit policy."""
    import app.services.retention_cleanup as rc

    monkeypatch.setattr(rc, "EVENTS_DAYS_DEFAULT", 0)
    monkeypatch.setattr(rc, "SNAPSHOTS_DAYS_DEFAULT", 0)
    monkeypatch.setattr(rc, "CLIPS_DAYS_DEFAULT", 0)

    company, pipeline, camera = await _seed_company(db_session, "Keep Forever")
    ev = _event(company, pipeline, camera, age_days=4000)
    db_session.add(ev)
    await db_session.commit()

    summary = await run_retention_pass(db_session)

    assert str(company.id) not in summary
    assert (await db_session.execute(select(Event.id))).scalars().all() == [ev.id]
