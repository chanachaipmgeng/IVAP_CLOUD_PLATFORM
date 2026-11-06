"""Service coverage: event_service (TestSessionLocal + tmp clips)."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.models.event import Event
from app.models.tenant import Company
from app.models.user import User, UserRole
from app.models.vision import AIModel, Camera, Pipeline, VideoRecording
from app.schemas.event_schema import EventCreate
from app.services import event_service as evsvc


async def _fetch_user(db, uid):
    u = await db.get(User, uid)
    assert u is not None
    return u


def _load_test_session_local():
    try:
        from tests.conftest import TestSessionLocal as _T
    except ImportError:  # pragma: no cover
        import importlib.util

        path = Path(__file__).resolve().parent / "conftest.py"
        spec = importlib.util.spec_from_file_location("_ivap_conftest", path)
        mod = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(mod)
        _T = mod.TestSessionLocal
    return _T


TestSessionLocal = _load_test_session_local()


@pytest.fixture(autouse=True)
def _settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_create_event_and_bulk_with_clip_recording(
    tmp_path, monkeypatch: pytest.MonkeyPatch
):
    clips = tmp_path / "clips"
    clips.mkdir()
    monkeypatch.setenv("CLIPS_DIR", str(clips))
    rel = "cam/sub/12_34_56.mp4"
    clip_file = clips / rel.replace("/", os.sep)
    clip_file.parent.mkdir(parents=True, exist_ok=True)
    clip_file.write_bytes(b"viddata")

    async with TestSessionLocal() as db:
        cid = uuid4()
        db.add(
            Company(
                id=cid,
                name="Ev Co",
                slug=f"ev-{uuid4().hex[:8]}",
                description="d",
            )
        )
        await db.flush()
        cam_id = uuid4()
        mdl_id = uuid4()
        pipe_id = uuid4()

        db.add(
            Camera(
                id=cam_id,
                company_id=cid,
                name="Gate",
                stream_url="rtsp://x",
                protocol="rtsp",
                is_active=True,
            )
        )
        db.add(
            AIModel(
                id=mdl_id,
                company_id=cid,
                name="Y",
                model_type="yolo",
                file_path="y.pt",
                version="1",
            )
        )
        db.add(
            Pipeline(
                id=pipe_id,
                company_id=cid,
                camera_id=cam_id,
                model_id=mdl_id,
                ai_config={},
                status="stopped",
                is_active=False,
            )
        )
        await db.commit()

        clip_url = f"/clips/{rel}"
        payload = {"note": "n"}
        e1 = await evsvc.create_event(
            db,
            EventCreate(
                pipeline_id=pipe_id,
                company_id=cid,
                camera_id=cam_id,
                event_type="alert",
                payload=payload,
                clip_url=clip_url,
                confidence=0.9,
            ),
        )
        await db.commit()
        recs = (
            (
                await db.execute(
                    select(VideoRecording).where(VideoRecording.camera_id == cam_id)
                )
            )
            .scalars()
            .all()
        )
        assert len(recs) == 1
        assert recs[0].size_bytes == len(b"viddata")
        assert recs[0].start_time == "12:34:56"

        bulk = await evsvc.create_events_bulk(
            db,
            [
                EventCreate(
                    pipeline_id=pipe_id,
                    company_id=cid,
                    camera_id=cam_id,
                    event_type="bulk",
                    payload=None,
                    clip_url=clip_url,
                )
            ],
        )
        await db.commit()
        assert len(bulk) == 1
        assert bulk[0].id != e1.id


def test_pipeline_label_and_event_to_response():
    assert evsvc._pipeline_label(None, None) == "Camera → Model"
    assert evsvc._pipeline_label("  A  ", None).startswith("A")
    mock_ev = MagicMock()
    mock_ev.id = uuid4()
    mock_ev.pipeline_id = uuid4()
    mock_ev.camera_id = uuid4()
    mock_ev.company_id = uuid4()
    mock_ev.event_type = "t"
    mock_ev.payload = {}
    mock_ev.snapshot_url = None
    mock_ev.clip_url = None
    mock_ev.confidence = None
    mock_ev.status = "pending"
    mock_ev.handled_by = None
    mock_ev.handled_at = None
    mock_ev.created_at = datetime.now(UTC)
    r = evsvc.event_to_response(
        mock_ev, camera_name="Cam", model_name="Mod", handled_by_name="H"
    )
    assert r.pipeline_label == "Cam → Mod"
    assert r.handled_by_name == "H"


@pytest.mark.asyncio
async def test_list_filters_get_handle_bulk_stats_delete(tmp_path, monkeypatch):
    clips = tmp_path / "c2"
    clips.mkdir()
    monkeypatch.setenv("CLIPS_DIR", str(clips))

    async with TestSessionLocal() as db:
        cid = uuid4()
        db.add(
            Company(
                id=cid,
                name="Ev2",
                slug=f"e2-{uuid4().hex[:8]}",
                description="d",
            )
        )
        await db.flush()
        cam_id = uuid4()
        mdl_id = uuid4()
        pipe_id = uuid4()
        user_id = uuid4()

        db.add(
            Camera(
                id=cam_id,
                company_id=cid,
                name="C1",
                stream_url="rtsp://y",
                protocol="rtsp",
            )
        )
        db.add(
            AIModel(
                id=mdl_id,
                company_id=cid,
                name="M1",
                model_type="yolo",
                file_path="w.pt",
            )
        )
        db.add(
            Pipeline(
                id=pipe_id,
                company_id=cid,
                camera_id=cam_id,
                model_id=mdl_id,
                ai_config={},
                status="stopped",
                is_active=False,
            )
        )
        db.add(
            User(
                id=user_id,
                company_id=cid,
                email=f"u{uuid4().hex[:6]}@t.com",
                hashed_password="x",
                full_name="Handler",
                role=UserRole.USER.value,
            )
        )
        await db.flush()

        now = datetime.now(UTC)
        ev_normal = Event(
            id=uuid4(),
            pipeline_id=pipe_id,
            camera_id=cam_id,
            company_id=cid,
            event_type="ppe",
            payload={"k": "v"},
            status="pending",
            severity="critical",
            created_at=now - timedelta(hours=1),
        )
        ev_pipe = Event(
            id=uuid4(),
            pipeline_id=pipe_id,
            camera_id=cam_id,
            company_id=cid,
            event_type="PIPELINE_x",
            payload={},
            status="pending",
            created_at=now,
        )
        db.add(ev_normal)
        db.add(ev_pipe)
        await db.commit()

        assert await evsvc.count_pending_events(db, cid) >= 1

        summ = await evsvc.events_status_summary(
            db, company_id=cid, event_type="ppe", q="ppe"
        )
        assert summ.total >= 1

        items, total, summ2 = await evsvc.list_events(
            db,
            company_id=cid,
            event_type="ppe",
            q="v",
            limit=10,
        )
        assert total == summ2.total
        assert len(items) >= 1

        stats = await evsvc.get_event_stats_by_camera(db, cid, hours=24)
        row = next(s for s in stats if s["camera_id"] == cam_id)
        assert row["critical"] >= 1

        got = await evsvc.get_event(db, ev_normal.id, cid)
        assert got.id == ev_normal.id

        resp = await evsvc.get_event_response(db, ev_normal.id, cid)
        assert resp.camera_name == "C1"

        actor = await _fetch_user(db, user_id)
        handled = await evsvc.handle_event(db, ev_normal.id, cid, "handled", actor)
        assert handled.status == "handled"

        ev2 = Event(
            id=uuid4(),
            pipeline_id=pipe_id,
            camera_id=cam_id,
            company_id=cid,
            event_type="bulk_pend",
            payload={},
            status="pending",
            created_at=now,
        )
        db.add(ev2)
        await db.commit()
        actor = await _fetch_user(db, user_id)
        n = await evsvc.bulk_handle_events(db, [ev2.id], "handled", cid, actor)
        assert n == 1

    # bulk delete with explicit ids + media
    async with TestSessionLocal() as db:
        cid = uuid4()
        db.add(
            Company(
                id=cid,
                name="Del",
                slug=f"dl-{uuid4().hex[:8]}",
                description="d",
            )
        )
        await db.flush()
        cam_id = uuid4()
        mdl_id = uuid4()
        pipe_id = uuid4()
        db.add(
            Camera(
                id=cam_id,
                company_id=cid,
                name="Dcam",
                stream_url="rtsp://z",
                protocol="rtsp",
            )
        )
        db.add(
            AIModel(
                id=mdl_id,
                company_id=cid,
                name="Md",
                model_type="yolo",
                file_path="z.pt",
            )
        )
        db.add(
            Pipeline(
                id=pipe_id,
                company_id=cid,
                camera_id=cam_id,
                model_id=mdl_id,
                ai_config={},
                status="stopped",
                is_active=False,
            )
        )
        await db.flush()

        snap = "/snapshots/del_ev.jpg"
        (tmp_path / "snapshots").mkdir(exist_ok=True)
        monkeypatch.setenv("SNAPSHOTS_DIR", str(tmp_path / "snapshots"))
        Path(tmp_path / "snapshots" / "del_ev.jpg").write_bytes(b"jpg")
        clip_rel = "z/00_00_01.mp4"
        clip_full = clips / clip_rel.replace("/", os.sep)
        clip_full.parent.mkdir(parents=True, exist_ok=True)
        clip_full.write_bytes(b"c")

        ev_del = Event(
            id=uuid4(),
            pipeline_id=pipe_id,
            camera_id=cam_id,
            company_id=cid,
            event_type="to_del",
            payload={},
            status="pending",
            snapshot_url=snap,
            clip_url=f"/clips/{clip_rel}",
        )
        db.add(ev_del)
        await db.commit()

        monkeypatch.setattr(evsvc, "remove_media_file", lambda p: True)
        d, m = await evsvc.bulk_delete_events(
            db, cid, event_ids=[ev_del.id], delete_media=True
        )
        await db.commit()
        assert d == 1
        assert m >= 1


@pytest.mark.asyncio
async def test_bulk_delete_filter_range():
    async with TestSessionLocal() as db:
        cid = uuid4()
        db.add(
            Company(
                id=cid,
                name="Rng",
                slug=f"rg-{uuid4().hex[:8]}",
                description="d",
            )
        )
        await db.flush()
        cam_id = uuid4()
        mdl_id = uuid4()
        pipe_id = uuid4()
        db.add(
            Camera(
                id=cam_id,
                company_id=cid,
                name="RC",
                stream_url="rtsp://r",
                protocol="rtsp",
            )
        )
        db.add(
            AIModel(
                id=mdl_id,
                company_id=cid,
                name="RM",
                model_type="yolo",
                file_path="r.pt",
            )
        )
        db.add(
            Pipeline(
                id=pipe_id,
                company_id=cid,
                camera_id=cam_id,
                model_id=mdl_id,
                ai_config={},
                status="stopped",
                is_active=False,
            )
        )
        await db.flush()
        t0 = datetime.now(UTC) - timedelta(minutes=5)
        db.add(
            Event(
                pipeline_id=pipe_id,
                camera_id=cam_id,
                company_id=cid,
                event_type="rng_e",
                payload={},
                status="pending",
                created_at=t0,
            )
        )
        await db.commit()
        d, _m = await evsvc.bulk_delete_events(
            db,
            cid,
            start_date=t0 - timedelta(seconds=1),
            end_date=datetime.now(UTC),
            delete_media=False,
        )
        await db.commit()
        assert d >= 1
