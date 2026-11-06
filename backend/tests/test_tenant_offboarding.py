"""Tenant offboarding media purge (app/services/tenant_offboarding_service.py)."""

from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog
from app.models.event import Event
from app.models.setting import CompanySetting
from app.models.tenant import Company, Location
from app.models.vision import Camera
from app.services import tenant_offboarding_service as offboard


def _wire_media_dirs(monkeypatch, root):
    """Point every media env var at a per-test tmp tree and return the roots."""
    dirs = {
        "SNAPSHOTS_DIR": "snapshots",
        "CLIPS_DIR": "clips",
        "CAMERA_PREVIEW_DIR": "camera_previews",
        "CAMERA_STREAMS_DIR": "camera_streams",
        "FLOOR_PLAN_DIR": "floor_plans",
        "COMPANY_LOGO_DIR": "company_logos",
        "TENANT_SOUND_DIR": "tenant_sounds",
        "USER_AVATAR_DIR": "user_avatars",
        "EXPORTS_DIR": "exports",
    }
    out = {}
    for env, leaf in dirs.items():
        p = root / leaf
        p.mkdir(parents=True, exist_ok=True)
        monkeypatch.setenv(env, str(p))
        out[env] = p
    return out


async def _seed_company_media(session: AsyncSession, company: Company, dirs, tag: str):
    """Create one file per media category + the two per-company subtrees for a
    company, wired to real DB rows. Returns the list of file paths created."""
    created = []

    def _mk(dir_key, name, content=b"x"):
        path = dirs[dir_key] / name
        path.write_bytes(content)
        created.append(path)
        return path

    # snapshot (+thumbnail) + clip on an event
    snap = _mk("SNAPSHOTS_DIR", f"{tag}_snap.jpg")
    _mk("SNAPSHOTS_DIR", f"{tag}_snap_thumb.jpg")
    clip = _mk("CLIPS_DIR", f"{tag}_clip.mp4")
    session.add(
        Event(
            id=uuid4(),
            pipeline_id=uuid4(),
            company_id=company.id,
            event_type="yolov8_detection",
            status="pending",
            snapshot_url=f"/snapshots/{snap.name}",
            clip_url=f"/clips/{clip.name}",
        )
    )

    # camera preview
    preview = _mk("CAMERA_PREVIEW_DIR", f"{tag}_preview.jpg")
    session.add(
        Camera(
            id=uuid4(),
            company_id=company.id,
            name=f"{tag} cam",
            stream_url="rtsp://x",
            protocol="rtsp",
            preview_image_url=f"/camera-previews/{preview.name}",
        )
    )

    # floor plan
    fp = _mk("FLOOR_PLAN_DIR", f"{tag}_plan.png")
    session.add(
        Location(
            id=uuid4(),
            company_id=company.id,
            name=f"{tag} loc",
            map_image_url=f"/floor-plans/{fp.name}",
        )
    )

    # company logo
    logo = _mk("COMPANY_LOGO_DIR", f"{tag}_logo.png")
    company.logo_url = f"/company-logos/{logo.name}"

    # custom tenant sound
    snd = _mk("TENANT_SOUND_DIR", f"{tag}_alarm.mp3")
    session.add(
        CompanySetting(
            id=uuid4(),
            company_id=company.id,
            sound_registry={
                "custom_sounds": [{"id": "s1", "url": f"/tenant-sounds/{snd.name}"}]
            },
        )
    )

    # per-company subtrees: a stream upload and an export artifact
    stream_dir = dirs["CAMERA_STREAMS_DIR"] / str(company.id)
    stream_dir.mkdir(parents=True, exist_ok=True)
    sf = stream_dir / f"{tag}_vod.mp4"
    sf.write_bytes(b"vod")
    created.append(sf)

    export_dir = dirs["EXPORTS_DIR"] / str(company.id)
    export_dir.mkdir(parents=True, exist_ok=True)
    ef = export_dir / f"{tag}_export.zip"
    ef.write_bytes(b"zip")
    created.append(ef)

    await session.commit()
    return created


@pytest.mark.asyncio
async def test_collect_lists_every_category(
    db_session, test_company, monkeypatch, tmp_path
):
    dirs = _wire_media_dirs(monkeypatch, tmp_path)
    await _seed_company_media(db_session, test_company, dirs, "acme")

    manifest = await offboard.collect_tenant_media(db_session, test_company.id)
    counts = manifest.counts()

    assert counts["snapshots"] == 2  # snapshot + thumbnail
    assert counts["clips"] == 1
    assert counts["camera_previews"] == 1
    assert counts["floor_plans"] == 1
    assert counts["company_logo"] == 1
    assert counts["tenant_sounds"] == 1
    assert counts["camera_streams"] == 1
    assert counts["exports"] == 1
    assert manifest.total_files() == 9
    assert manifest.total_bytes() > 0


@pytest.mark.asyncio
async def test_dry_run_deletes_nothing(db_session, test_company, monkeypatch, tmp_path):
    dirs = _wire_media_dirs(monkeypatch, tmp_path)
    created = await _seed_company_media(db_session, test_company, dirs, "acme")

    report = await offboard.purge_tenant_media(
        db_session, test_company.id, dry_run=True
    )

    assert report["dry_run"] is True
    assert report["total_files"] == len(created)
    assert all(p.exists() for p in created)  # nothing removed


@pytest.mark.asyncio
async def test_purge_deletes_all_and_audits(
    db_session, test_company, monkeypatch, tmp_path
):
    dirs = _wire_media_dirs(monkeypatch, tmp_path)
    created = await _seed_company_media(db_session, test_company, dirs, "acme")

    report = await offboard.purge_tenant_media(
        db_session, test_company.id, dry_run=False
    )
    await db_session.commit()

    assert report["dry_run"] is False
    assert report["files_deleted"] == len(created)
    assert not any(p.exists() for p in created)
    # subtrees removed wholesale
    assert not (dirs["CAMERA_STREAMS_DIR"] / str(test_company.id)).exists()
    assert not (dirs["EXPORTS_DIR"] / str(test_company.id)).exists()

    audit = (
        (
            await db_session.execute(
                select(AuditLog).where(AuditLog.action == "tenant.media_purged")
            )
        )
        .scalars()
        .all()
    )
    assert len(audit) == 1
    assert str(audit[0].company_id) == str(test_company.id)


@pytest.mark.asyncio
async def test_purge_does_not_touch_other_tenants(
    db_session, test_company, monkeypatch, tmp_path
):
    dirs = _wire_media_dirs(monkeypatch, tmp_path)
    other = Company(id=uuid4(), name="Other Co", slug="other-co")
    db_session.add(other)
    await db_session.commit()

    mine = await _seed_company_media(db_session, test_company, dirs, "acme")
    theirs = await _seed_company_media(db_session, other, dirs, "other")

    await offboard.purge_tenant_media(db_session, test_company.id, dry_run=False)
    await db_session.commit()

    assert not any(p.exists() for p in mine)
    assert all(p.exists() for p in theirs)  # the other tenant is untouched
    assert (dirs["CAMERA_STREAMS_DIR"] / str(other.id)).exists()


@pytest.mark.asyncio
async def test_empty_tenant_reports_nothing(
    db_session, test_company, monkeypatch, tmp_path
):
    _wire_media_dirs(monkeypatch, tmp_path)
    report = await offboard.purge_tenant_media(
        db_session, test_company.id, dry_run=True
    )
    assert report["total_files"] == 0
    assert report["counts"] == {}
