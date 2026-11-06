"""Light coverage: notification_service, vision_service, superadmin_service helpers."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.core.exceptions import BadRequestException
from app.models.setting import CompanySetting
from app.models.tenant import Company
from app.models.user import User, UserRole
from app.models.vision import AIModel, Camera, Pipeline
from app.services import notification_service as ns
from app.services import superadmin_service as sas
from app.services import vision_service as vs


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


def test_notification_pure_helpers(monkeypatch):
    assert ns._extract_matched_names({}) == []
    assert ns._extract_matched_names(
        {"payload": {"detections": [{"label": "face:john", "matched_user": "Alice"}]}}
    ) == ["Alice"]
    assert ns._extract_matched_names(
        {
            "payload": {
                "detections": [{"label": "face:Unknown person", "matched_user": None}]
            }
        }
    ) == ["Unknown Person"]

    monkeypatch.setenv("PUBLIC_BASE_URL", "https://api.example")
    assert ns._build_snapshot_url("/snapshots/a.jpg").startswith("https://api.example")

    assert ns._channel_allowed("line", None) is True
    assert ns._channel_allowed("line", {"channel_subset": []}) is False
    assert ns._channel_allowed("line", {"channel_subset": ["Line"]}) is True
    assert ns._channel_allowed("line", {"channel_subset": ["line"]}) is True

    assert ns._pipeline_notify_allows(None, "ppe") is True
    assert ns._pipeline_notify_allows({"enabled": False}, "ppe") is False
    assert ns._pipeline_notify_allows({"for_event_types": ["ppe"]}, "ppe") is True


@pytest.mark.asyncio
async def test_resolve_camera_name_and_notify_early_return(monkeypatch):
    cid = uuid4()
    cam_id = uuid4()

    async with TestSessionLocal() as db:
        db.add(Company(id=cid, name="N", slug=f"n-{uuid4().hex[:8]}", description="d"))
        await db.flush()
        db.add(
            Camera(
                id=cam_id,
                company_id=cid,
                name="Lobby",
                stream_url="rtsp://x",
                protocol="rtsp",
            )
        )
        st = CompanySetting(company_id=cid, notification_enabled=False)
        db.add(st)
        await db.commit()

        name = await ns._resolve_camera_name(db, cid, str(cam_id))
        assert name == "Lobby"

        mock_record = AsyncMock()
        monkeypatch.setattr(
            "app.services.notification_delivery_service.record_delivery", mock_record
        )
        await ns.notify_event(
            db,
            company_id=cid,
            event_type="ppe",
            event_data={"camera_id": str(cam_id)},
        )
        mock_record.assert_not_awaited()


def test_superadmin_safe_weight_filename():
    assert "weird" in sas._safe_weight_filename("../weird name!.pt")


@pytest.mark.asyncio
async def test_resolve_company_id_and_list_pipelines_filter():
    async with TestSessionLocal() as db:
        cid = uuid4()
        db.add(Company(id=cid, name="V", slug=f"v-{uuid4().hex[:8]}", description="d"))
        await db.flush()
        sa = User(
            id=uuid4(),
            company_id=None,
            email=f"sa{uuid4().hex[:6]}@ivap.io",
            hashed_password="x",
            full_name="SA",
            role=UserRole.SUPERADMIN.value,
        )
        tenant = User(
            id=uuid4(),
            company_id=cid,
            email=f"t{uuid4().hex[:6]}@t.com",
            hashed_password="x",
            full_name="T",
            role=UserRole.USER.value,
        )
        db.add(sa)
        db.add(tenant)
        await db.commit()

        with pytest.raises(BadRequestException) as ei:
            vs._resolve_company_id(sa, None)
        assert "company_id" in ei.value.detail.lower()

        assert vs._resolve_company_id(sa, cid) == cid
        assert vs._resolve_company_id(tenant, None) == cid

        cam_id = uuid4()
        mdl_id = uuid4()
        db.add(
            Camera(
                id=cam_id,
                company_id=cid,
                name="C",
                stream_url="rtsp://z",
                protocol="rtsp",
            )
        )
        db.add(
            AIModel(
                id=mdl_id,
                company_id=cid,
                name="M",
                model_type="yolo",
                file_path="f.pt",
            )
        )
        db.add(
            Pipeline(
                id=uuid4(),
                company_id=cid,
                camera_id=cam_id,
                model_id=mdl_id,
                ai_config={"a": 1},
                status="stopped",
                is_active=False,
            )
        )
        await db.commit()

        rows, total = await vs.list_pipelines(
            db, cid, skip=0, limit=50, status="stopped"
        )
        assert total >= 1
        assert any(p.camera is not None for p in rows)
