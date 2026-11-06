"""Targeted coverage for app.services.camera_service."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.core.exceptions import (
    BadRequestException,
    ForbiddenException,
    NotFoundException,
)
from app.models.tenant import Company, Location
from app.models.user import User, UserRole
from app.models.vision import AIModel, Camera, Pipeline
from app.schemas.vision_schema import CameraCreate, CameraUpdate
from app.services import camera_service as cs
from app.utils.browser_feed import format_browser_stream_url


def _load_test_session_local():
    try:
        from tests.conftest import TestSessionLocal as _T
    except ImportError:  # pragma: no cover
        import importlib.util
        from pathlib import Path

        path = Path(__file__).resolve().parent / "conftest.py"
        spec = importlib.util.spec_from_file_location("_ivap_conftest", path)
        mod = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(mod)
        _T = mod.TestSessionLocal
    return _T


TestSessionLocal = _load_test_session_local()


@pytest.fixture
def _no_quota(monkeypatch):
    monkeypatch.setattr(
        cs.company_quota_service, "assert_can_add_camera", AsyncMock(return_value=None)
    )


@pytest.mark.asyncio
async def test_resolve_company_id_errors():
    u_no_co = User(
        id=uuid4(),
        email="u1@x.com",
        hashed_password="x",
        full_name="U",
        role=UserRole.USER.value,
        company_id=None,
    )
    with pytest.raises(ForbiddenException):
        cs._resolve_company_id(u_no_co, None)

    sa = User(
        id=uuid4(),
        email="sa@x.com",
        hashed_password="x",
        full_name="S",
        role=UserRole.SUPERADMIN.value,
        company_id=None,
    )
    with pytest.raises(BadRequestException):
        cs._resolve_company_id(sa, None)


@pytest.mark.asyncio
async def test_list_cameras_filters(monkeypatch, _no_quota):
    async with TestSessionLocal() as db:
        co = Company(
            id=uuid4(),
            name="LCo",
            slug=f"lco-{uuid4().hex[:8]}",
            description="",
        )
        db.add(co)
        await db.flush()
        db.add_all(
            [
                Camera(
                    id=uuid4(),
                    company_id=co.id,
                    name="Alpha RTSP",
                    stream_url="rtsp://a",
                    protocol="rtsp",
                    is_active=True,
                ),
                Camera(
                    id=uuid4(),
                    company_id=co.id,
                    name="Beta RTSP",
                    stream_url="rtsp://beta/x",
                    protocol="rtsp",
                    is_active=False,
                ),
            ]
        )
        await db.commit()
        cid = co.id

    async with TestSessionLocal() as db:
        items, total = await cs.list_cameras(db, cid, q="alpha")
        assert total == 1
        assert "alpha" in items[0].name.lower()

        items2, total2 = await cs.list_cameras(
            db, cid, protocol="rtsp", is_active=False
        )
        assert total2 == 1
        assert items2[0].name.startswith("Beta")


@pytest.mark.asyncio
async def test_create_get_update_delete_camera(monkeypatch, _no_quota):
    admin = User(
        id=uuid4(),
        email="adm@x.com",
        hashed_password="x",
        full_name="A",
        role=UserRole.COMPANY_ADMIN.value,
        company_id=uuid4(),
    )
    redis = AsyncMock()
    rs_cls = MagicMock()
    rs_inst = MagicMock()
    rs_inst.set_browser_feed_meta = AsyncMock()
    rs_inst.delete_browser_feed_meta = AsyncMock()
    rs_cls.return_value = rs_inst

    async with TestSessionLocal() as db:
        co = Company(
            id=admin.company_id,
            name="CCo",
            slug=f"cco-{uuid4().hex[:8]}",
            description="",
        )
        db.add(co)
        foreign_co = Company(
            id=uuid4(),
            name="OtherCo",
            slug=f"othco-{uuid4().hex[:8]}",
            description="",
        )
        db.add(foreign_co)
        await db.flush()
        loc = Location(id=uuid4(), company_id=co.id, name="L1")
        db.add(loc)
        wrong_loc = Location(id=uuid4(), company_id=foreign_co.id, name="Other")
        db.add(wrong_loc)
        await db.flush()
        loc_id = loc.id
        wid_loc = wrong_loc.id
        cid = co.id

        cc = CameraCreate(
            name="Cam1",
            stream_url="rtsp://x",
            protocol="rtsp",
            company_id=cid,
            location_id=loc_id,
        )
        cam = await cs.create_camera(db, cc, user=admin, redis=redis)
        assert cam.location_id == loc_id

        with pytest.raises(BadRequestException):
            await cs.create_camera(
                db,
                CameraCreate(
                    name="BadLoc",
                    stream_url="rtsp://z",
                    protocol="rtsp",
                    company_id=cid,
                    location_id=wid_loc,
                ),
                user=admin,
            )

        with patch.object(cs, "RedisService", rs_cls):
            bc = CameraCreate(
                name="Browser",
                stream_url="",
                protocol="browser",
                company_id=cid,
            )
            bcam = await cs.create_camera(db, bc, user=admin, redis=redis)
            bcam_id = bcam.id

        with pytest.raises(BadRequestException):
            await cs.create_camera(
                db,
                CameraCreate(
                    name="B2",
                    stream_url="",
                    protocol="browser",
                    company_id=cid,
                ),
                user=admin,
                redis=None,
            )

        b3 = CameraCreate.model_construct(
            name="B3",
            stream_url="browser://not-valid-uuid",
            protocol="browser",
            company_id=cid,
        )
        with pytest.raises(BadRequestException):
            await cs.create_camera(db, b3, user=admin, redis=redis)

        await db.commit()
        foreign_id = foreign_co.id

    async with TestSessionLocal() as db:
        with pytest.raises(NotFoundException):
            await cs.get_camera(db, cam.id, foreign_id)

        got = await cs.get_camera(db, cam.id, cid)
        assert got.name == "Cam1"

        cu = CameraUpdate(name="Cam1-renamed")
        updated, nstop = await cs.update_camera(db, cam.id, cu, cid, redis=None)
        assert updated.name == "Cam1-renamed"
        assert nstop == 0

        am = AIModel(
            id=uuid4(),
            company_id=cid,
            name="m",
            model_type="yolo",
            file_path="w.pt",
        )
        db.add(am)
        await db.flush()
        pipe = Pipeline(
            id=uuid4(),
            company_id=cid,
            camera_id=cam.id,
            model_id=am.id,
            status="running",
            is_active=True,
        )
        db.add(pipe)
        await db.commit()

    async with TestSessionLocal() as db:
        cu2 = CameraUpdate(stream_url="rtsp://changed", protocol="rtsp")
        _updated2, nstop2 = await cs.update_camera(db, cam.id, cu2, cid, redis=redis)
        assert nstop2 == 1

    redis.enqueue_task = AsyncMock()
    redis.reset_mock()

    async with TestSessionLocal() as db:
        with patch.object(cs, "RedisService", rs_cls):
            await cs.delete_camera(db, bcam_id, cid, redis=redis)
        rs_inst.delete_browser_feed_meta.assert_awaited()


@pytest.mark.asyncio
async def test_stop_running_pipelines_for_camera(monkeypatch, _no_quota):
    redis = AsyncMock()
    rs_cls = MagicMock()
    rs_inst = MagicMock()
    rs_inst.enqueue_task = AsyncMock()
    rs_inst.publish_event = AsyncMock()
    rs_cls.return_value = rs_inst

    async with TestSessionLocal() as db:
        co = Company(
            id=uuid4(),
            name="PCo",
            slug=f"pco-{uuid4().hex[:8]}",
            description="",
        )
        db.add(co)
        await db.flush()
        cam = Camera(
            id=uuid4(),
            company_id=co.id,
            name="P",
            stream_url="rtsp://p",
            protocol="rtsp",
            is_active=True,
        )
        db.add(cam)
        am = AIModel(
            id=uuid4(),
            company_id=co.id,
            name="m2",
            model_type="yolo",
            file_path="z.pt",
        )
        db.add(am)
        await db.flush()
        pipe = Pipeline(
            id=uuid4(),
            company_id=co.id,
            camera_id=cam.id,
            model_id=am.id,
            status="running",
            is_active=True,
        )
        db.add(pipe)
        await db.commit()
        cid = co.id
        cam_id = cam.id

    async with TestSessionLocal() as db:
        with patch.object(cs, "RedisService", rs_cls):
            n = await cs.stop_running_pipelines_for_camera(db, cam_id, cid, redis)
            await db.commit()
        assert n == 1
        rs_inst.enqueue_task.assert_awaited()
        rs_inst.publish_event.assert_awaited()

    async with TestSessionLocal() as db:
        with patch.object(cs, "RedisService", rs_cls):
            n0 = await cs.stop_running_pipelines_for_camera(db, cam_id, cid, redis)
        assert n0 == 0


@pytest.mark.asyncio
async def test_restore_browser_feed_meta_variants(monkeypatch, _no_quota):
    redis = AsyncMock()
    rs_cls = MagicMock()
    rs_inst = MagicMock()
    rs_inst.set_browser_feed_meta = AsyncMock()
    rs_cls.return_value = rs_inst

    async with TestSessionLocal() as db:
        assert (
            await cs.restore_browser_feed_meta_if_missing(db, redis, "  ", None, "user")
            is False
        )

        co = Company(
            id=uuid4(),
            name="RF",
            slug=f"rf-{uuid4().hex[:8]}",
            description="",
        )
        db.add(co)
        fid = uuid4()
        db.add(
            Camera(
                id=uuid4(),
                company_id=co.id,
                name="Br",
                stream_url=format_browser_stream_url(fid),
                protocol="browser",
                is_active=True,
            )
        )
        await db.commit()

        assert (
            await cs.restore_browser_feed_meta_if_missing(
                db, redis, str(fid), None, UserRole.SUPERADMIN.value
            )
            is True
        )

        assert (
            await cs.restore_browser_feed_meta_if_missing(
                db, redis, str(fid), None, "company_admin"
            )
            is False
        )

        assert (
            await cs.restore_browser_feed_meta_if_missing(
                db, redis, str(fid), "not-a-uuid", "company_admin"
            )
            is False
        )

        assert (
            await cs.restore_browser_feed_meta_if_missing(
                db, redis, str(uuid4()), str(co.id), "company_admin"
            )
            is False
        )


@pytest.mark.asyncio
async def test_upload_preview_and_stream_validation(monkeypatch, _no_quota):
    store = MagicMock()
    store.save = MagicMock(return_value="/camera_previews/x.jpg")
    monkeypatch.setattr(cs, "get_media_storage", lambda: store)
    monkeypatch.setattr(cs, "delete_stored_media", MagicMock())

    async with TestSessionLocal() as db:
        co = Company(
            id=uuid4(),
            name="Up",
            slug=f"up-{uuid4().hex[:8]}",
            description="",
        )
        db.add(co)
        await db.flush()
        cam = Camera(
            id=uuid4(),
            company_id=co.id,
            name="UpCam",
            stream_url="rtsp://u",
            protocol="rtsp",
            is_active=True,
        )
        db.add(cam)
        await db.commit()
        cid = co.id
        cam_id = cam.id

    async with TestSessionLocal() as db:
        with pytest.raises(BadRequestException):
            await cs.upload_preview_image(db, cam_id, cid, b"x", "x.gif")
        with pytest.raises(BadRequestException):
            await cs.upload_preview_image(db, cam_id, cid, b"x" * 6_000_000, "x.jpg")

        await cs.upload_preview_image(db, cam_id, cid, b"jpegbytes", "p.jpeg")

    big = b"x" * (cs._MAX_UPLOAD + 1)
    async with TestSessionLocal() as db:
        with pytest.raises(BadRequestException):
            await cs.save_uploaded_stream_file(db, cam_id, cid, b"v", "v.txt")
        with pytest.raises(BadRequestException):
            await cs.save_uploaded_stream_file(db, cam_id, cid, big, "v.mp4")
        await cs.save_uploaded_stream_file(db, cam_id, cid, b"data", "clip.mov")
