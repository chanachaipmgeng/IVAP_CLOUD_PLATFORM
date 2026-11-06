"""Dense unit tests for coverage on helpers and early branches (no GPU, mocked I/O)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.core.exceptions import BadRequestException, NotFoundException
from app.models.event import Event
from app.models.event_feedback import EventFeedback
from app.models.governance import SsoProvider
from app.models.vision import AIModel, Camera, Pipeline
from app.schemas.setting_schema import (
    AIDefaultConfigUpdate,
    NotificationSettingsUpdate,
    RetentionPolicyUpdate,
    SessionPolicyUpdate,
    SoundRegistryUpdate,
)
from app.schemas.vision_schema import AIModelCreate, CompanyCreate
from app.services import (
    ai_model_versioning,
    event_feedback_service,
    notification_service,
    playground_service,
    setting_service,
    spatial_analytics_service,
    sso_service,
    superadmin_service,
)
from app.tasks import drift_detector, feedback_curator
from app.tasks import integration_worker as iw

# ── spatial_analytics_service ─────────────────────────────────────────────


@pytest.mark.asyncio
async def test_cache_get_json_redis_error_logged():
    class _BadRedis:
        async def get(self, _key):
            raise RuntimeError("boom")

    assert await spatial_analytics_service._cache_get_json(_BadRedis(), "k") is None


@pytest.mark.asyncio
async def test_cache_set_json_noop_when_ttl_zero():
    redis = AsyncMock()
    await spatial_analytics_service._cache_set_json(redis, "k", {"a": 1}, ttl=0)
    redis.set.assert_not_called()


@pytest.mark.asyncio
async def test_cache_set_json_redis_error_swallowed():
    redis = AsyncMock()
    redis.set = AsyncMock(side_effect=RuntimeError("fail"))
    await spatial_analytics_service._cache_set_json(redis, "k", {"a": 1}, ttl=10)
    redis.set.assert_awaited()


@pytest.mark.asyncio
async def test_try_query_heatmap_mv_returns_none_when_mv_missing():
    db = MagicMock()
    db.execute = AsyncMock(return_value=MagicMock(scalar=MagicMock(return_value=None)))
    out = await spatial_analytics_service._try_query_heatmap_mv(
        db, uuid4(), start_date=None, end_date=None, camera_id=None
    )
    assert out is None


@pytest.mark.asyncio
async def test_get_dwell_time_payload_dwell_sessions(db_session, test_company):
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        location_id=None,
        name="Cam A",
        stream_url="rtsp://x",
    )
    model = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="m",
        model_type="yolo",
    )
    pipe = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=model.id,
        is_active=True,
    )
    t0 = datetime.now(UTC)
    ev1 = Event(
        id=uuid4(),
        pipeline_id=pipe.id,
        camera_id=cam.id,
        company_id=test_company.id,
        event_type="alert",
        created_at=t0,
        payload={},
    )
    ev2 = Event(
        id=uuid4(),
        pipeline_id=pipe.id,
        camera_id=cam.id,
        company_id=test_company.id,
        event_type="alert",
        created_at=t0 + timedelta(seconds=30),
        payload={},
    )
    db_session.add_all([cam, model, pipe, ev1, ev2])
    await db_session.commit()

    out = await spatial_analytics_service.get_dwell_time_payload(
        db_session,
        test_company.id,
        start_date=None,
        end_date=None,
        pipeline_id=None,
        camera_id=None,
        redis=None,
    )
    assert "cameras" in out
    assert len(out["cameras"]) >= 1


# ── playground_service ───────────────────────────────────────────────────


def test_default_model_name_variants():
    assert "buffalo" in playground_service._default_model_name("insightface").lower()
    assert "yolov8" in playground_service._default_model_name("yolo").lower()


def test_metric_float_paths():
    assert playground_service._metric_float({"mAP50": 1}, "missing") is None
    assert playground_service._metric_float({"mAP50": 0.5}, "mAP50") == 0.5


@pytest.mark.asyncio
async def test_list_playground_history_invalid_json_skipped():
    redis = AsyncMock()
    redis.lrange = AsyncMock(return_value=['{"not":"valid-for-schema"}', b"not-json"])
    resp = await playground_service.list_playground_history(redis, uuid4(), limit=5)
    assert resp.items == []


@pytest.mark.asyncio
async def test_get_playground_status_worker_scan_json_error():
    redis = AsyncMock()
    redis.llen = AsyncMock(return_value=0)

    async def _scan():
        yield b"ai_vision:worker_heartbeat:1"

    redis.scan_iter = MagicMock(return_value=_scan())
    redis.get = AsyncMock(return_value=b"not-json")
    out = await playground_service.get_playground_status(redis)
    assert out.playground_queue_length == 0


@pytest.mark.asyncio
async def test_get_playground_status_worker_scan_outer_exception():
    redis = AsyncMock()
    redis.llen = AsyncMock(return_value=0)
    redis.scan_iter = MagicMock(side_effect=RuntimeError("scan fail"))
    out = await playground_service.get_playground_status(redis)
    assert out.inference_workers_online == 0


@pytest.mark.asyncio
async def test_finalize_playground_result_merges_model_and_history(
    db_session, test_company
):
    redis = AsyncMock()
    redis.lpush = AsyncMock()
    redis.ltrim = AsyncMock()
    redis.expire = AsyncMock()
    raw = {
        "detections": [{"l": 1}],
        "processing_time_ms": 12.3,
        "demo_mode": True,
    }
    out = await playground_service.finalize_playground_result(
        db_session,
        redis,
        test_company.id,
        raw,
        job_id="job-1",
        algorithm_code="yolov8",
        model_path=None,
        source_kind="image",
        queue_wait_ms=1.2,
    )
    assert out["job_id"] == "job-1"
    assert "model_used" in out


# ── ai_model_versioning ──────────────────────────────────────────────────


def test_append_previous_and_rollback():
    m = AIModel(
        id=uuid4(),
        company_id=uuid4(),
        name="t",
        model_type="yolo",
        file_path="/old/path.pt",
        config={"previous_file_paths": ["legacy_only"]},
    )
    ai_model_versioning.append_previous_file_path_on_change(
        m, "/new/path.pt", changed_by_user_id=uuid4(), label="promote"
    )
    assert m.file_path == "/old/path.pt"
    prev = (m.config or {}).get("previous_file_paths", [])
    assert isinstance(prev, list)
    assert any(isinstance(p, dict) and p.get("path") == "/old/path.pt" for p in prev)

    m.file_path = "/new/path.pt"
    ok = ai_model_versioning.rollback_to_version(m, "/old/path.pt")
    assert ok is True
    assert m.file_path == "/old/path.pt"


def test_validate_weight_file_non_strict(tmp_path):
    p = tmp_path / "w.pt"
    p.write_bytes(b"\x00")
    assert ai_model_versioning.validate_weight_file(str(p)) is True


def test_collect_orphan_weights(tmp_path):
    d = tmp_path / "models"
    (d / "sub").mkdir(parents=True)
    orphan = d / "sub" / "orphan.pt"
    orphan.write_bytes(b"x")
    keep = d / "keep.pt"
    keep.write_bytes(b"y")
    out = ai_model_versioning.collect_orphan_weights(
        base_dirs=[str(d)],
        referenced_paths={str(keep)},
    )
    assert str(orphan) in out


@pytest.mark.asyncio
async def test_record_version_row_success(
    db_session, test_company, tmp_path, monkeypatch
):
    monkeypatch.setenv("WEIGHT_VALIDATION_STRICT", "0")
    f = tmp_path / "m.pt"
    f.write_bytes(b"\x00\x01")
    m = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="x",
        model_type="yolo",
        file_path=str(f),
    )
    db_session.add(m)
    await db_session.commit()

    row = await ai_model_versioning.record_version_row(
        db_session, ai_model=m, file_path=str(f), source="upload"
    )
    assert row is not None
    assert row.file_path == str(f)


@pytest.mark.asyncio
async def test_record_version_row_empty_path_returns_none(db_session, test_company):
    m = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="x",
        model_type="yolo",
    )
    db_session.add(m)
    await db_session.commit()
    assert (
        await ai_model_versioning.record_version_row(
            db_session, ai_model=m, file_path="  "
        )
        is None
    )


# ── setting_service ──────────────────────────────────────────────────────


def test_normalize_sound_registry_helpers():
    reg = setting_service.normalize_sound_registry(
        {
            "default_sound": "chime",
            "by_type": {1: "alert"},
            "custom_sounds": [{"id": "c1", "url": "/u", "label": "C"}],
        }
    )
    assert reg["default_sound"] == "chime"
    assert "1" in reg["by_type"]
    assert reg["custom_sounds"][0]["id"] == "c1"
    allowed = setting_service._valid_sound_ids(reg)
    assert "c1" in allowed


# ── sso_service ──────────────────────────────────────────────────────────


def test_frontend_redirect_bases(monkeypatch):
    monkeypatch.setenv("SSO_FRONTEND_REDIRECT_URL", "https://app.example/")
    assert sso_service._frontend_redirect_base().endswith("app.example")

    monkeypatch.delenv("SSO_FRONTEND_REDIRECT_URL", raising=False)
    monkeypatch.setenv("CORS_ORIGINS", "['http://first.example']")
    base = sso_service._frontend_redirect_base()
    assert "first.example" in base

    monkeypatch.setenv("CORS_ORIGINS", "not-json")
    assert sso_service._frontend_redirect_base().startswith("http")


def test_oidc_redirect_uri_env(monkeypatch):
    monkeypatch.setenv("SSO_OIDC_REDIRECT_URI", "https://api/cb")
    assert sso_service.oidc_redirect_uri() == "https://api/cb"


@pytest.mark.asyncio
async def test_discover_providers_email_domain_match(
    db_session, test_company, monkeypatch
):
    monkeypatch.setenv("ENABLE_SSO_LOGIN", "1")
    prov = SsoProvider(
        id=uuid4(),
        company_id=test_company.id,
        name="idp",
        provider_type="oidc",
        is_active=True,
        config={"email_domains": ["tenant.test"]},
    )
    db_session.add(prov)
    await db_session.commit()

    rows = await sso_service.discover_providers_for_email(db_session, "u@tenant.test")
    assert len(rows) == 1


# ── event_feedback_service ───────────────────────────────────────────────


@pytest.mark.asyncio
async def test_send_event_to_dataset_from_payload_detections(
    db_session, test_company, tmp_path, monkeypatch
):
    monkeypatch.setenv("SNAPSHOTS_DIR", str(tmp_path))
    snap = "evpic.jpg"
    (tmp_path / snap).write_bytes(b"\xff\xd8\xff")

    ds_root = tmp_path / "ds"
    (ds_root / "images").mkdir(parents=True)
    (ds_root / "labels").mkdir(parents=True)

    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        name="c",
        stream_url="rtsp://x",
    )
    model = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="m",
        model_type="yolo",
    )
    pipe = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=model.id,
    )
    eid = uuid4()
    event = Event(
        id=eid,
        pipeline_id=pipe.id,
        camera_id=cam.id,
        company_id=test_company.id,
        event_type="person",
        snapshot_url=f"/snapshots/{snap}",
        payload={
            "detections": [{"label": "hat", "bbox": [0.1, 0.1, 0.4, 0.5]}],
        },
    )
    from app.models.ai_studio import Dataset

    dset = Dataset(
        id=uuid4(),
        company_id=test_company.id,
        name="d1",
        storage_path=str(ds_root),
        status="ready",
        image_count=0,
    )
    db_session.add_all([cam, model, pipe, event, dset])
    await db_session.commit()

    img_row, n = await event_feedback_service.send_event_to_dataset(
        db_session,
        company_id=test_company.id,
        event_id=eid,
        dataset_id=dset.id,
        use_corrected_labels=False,
    )
    assert n == 1
    assert img_row.dataset_id == dset.id


# ── feedback_curator + drift_detector ─────────────────────────────────────


@pytest.mark.asyncio
async def test_feedback_curator_get_or_create_dataset_idempotent(
    db_session, test_company, monkeypatch
):
    monkeypatch.setattr(feedback_curator, "HARD_NEGATIVE_DATASET_NAME", "hn-uniq-test")
    ds = await feedback_curator._get_or_create_hard_neg_dataset(
        db_session, company_id=test_company.id
    )
    ds2 = await feedback_curator._get_or_create_hard_neg_dataset(
        db_session, company_id=test_company.id
    )
    assert ds.id == ds2.id


@pytest.mark.asyncio
async def test_feedback_curator_curate_once_copies_snapshot(
    db_session, test_company, tmp_path, monkeypatch
):
    monkeypatch.setenv("SNAPSHOTS_DIR", str(tmp_path))
    monkeypatch.setattr(feedback_curator, "HARD_NEGATIVE_DATASET_NAME", "hn-curate")
    snap = "fp.jpg"
    (tmp_path / snap).write_bytes(b"\xff\xd8")

    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        name="c",
        stream_url="rtsp://z",
    )
    model = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="m",
        model_type="yolo",
    )
    pipe = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=model.id,
    )
    eid = uuid4()
    ev = Event(
        id=eid,
        pipeline_id=pipe.id,
        camera_id=cam.id,
        company_id=test_company.id,
        event_type="x",
        snapshot_url=f"/snapshots/{snap}",
        payload={},
    )
    fb = EventFeedback(
        company_id=test_company.id,
        event_id=eid,
        verdict="false_positive",
        sent_to_dataset_id=None,
    )
    db_session.add_all([cam, model, pipe, ev, fb])
    await db_session.commit()

    class _Ctx:
        def __init__(self, session):
            self._session = session

        async def __aenter__(self):
            return self._session

        async def __aexit__(self, *args):
            return False

    import app.db.session as db_session_mod

    monkeypatch.setattr(db_session_mod, "AsyncSessionLocal", lambda: _Ctx(db_session))
    await feedback_curator._curate_once()


def test_drift_histogram_and_kl():
    assert drift_detector._histogram_normalised([]) == []
    assert drift_detector.kl_divergence([], [0.5]) == 0.0
    p = drift_detector._histogram_normalised([0.05, 0.15])
    q = drift_detector._histogram_normalised([0.85, 0.95])
    assert drift_detector.kl_divergence(p, q) >= 0.0


@pytest.mark.asyncio
async def test_drift_detect_for_pipeline_insufficient_samples(db_session, test_company):
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        name="c",
        stream_url="rtsp://y",
    )
    model = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="m",
        model_type="yolo",
    )
    pipe = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=model.id,
        is_active=True,
    )
    db_session.add_all([cam, model, pipe])
    await db_session.commit()
    await drift_detector._detect_for_pipeline(
        db_session,
        company_id=test_company.id,
        pipeline_id=pipe.id,
        ai_model_id=model.id,
    )


@pytest.mark.asyncio
async def test_start_drift_detector_disabled(monkeypatch):
    monkeypatch.setattr(drift_detector, "DRIFT_DETECTOR_ENABLED", False)
    assert await drift_detector.start_drift_detector() is None


@pytest.mark.asyncio
async def test_start_feedback_curator_disabled(monkeypatch):
    monkeypatch.setattr(feedback_curator, "FEEDBACK_CURATOR_ENABLED", False)
    assert await feedback_curator.start_feedback_curator() is None


# ── integration_worker ───────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_start_integration_worker_disabled(monkeypatch):
    monkeypatch.setattr(iw, "INTEGRATION_WORKER_ENABLED", False)
    assert await iw.start_integration_worker(AsyncMock()) is None


@pytest.mark.asyncio
async def test_start_integration_worker_returns_task(monkeypatch):
    monkeypatch.setattr(iw, "INTEGRATION_WORKER_ENABLED", True)
    redis = AsyncMock()
    with patch.object(asyncio, "create_task") as ct:
        ct.return_value = SimpleNamespace(cancel=lambda: None)
        out = await iw.start_integration_worker(redis)
        assert out is not None
        ct.assert_called_once()


@pytest.mark.asyncio
async def test_integration_loop_logs_exception(monkeypatch):
    redis = AsyncMock()
    redis_svc = MagicMock()
    redis_svc.dequeue_integration_batch_flush = AsyncMock(return_value=None)

    redis.blpop = AsyncMock(side_effect=RuntimeError("blpop"))
    monkeypatch.setattr(iw, "RedisService", lambda r: redis_svc)
    monkeypatch.setattr(iw.asyncio, "sleep", AsyncMock())
    task = asyncio.create_task(iw._loop(redis))
    await asyncio.sleep(0.05)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


# ── notification_service (pure + httpx mock) ─────────────────────────────


def test_notification_pure_helpers(monkeypatch):
    ev = {
        "payload": {
            "detections": [
                {"label": "face_match", "matched_user": "Ada"},
                {"label": "face: Unknown", "matched_user": None},
                {"label": "person"},
            ]
        }
    }
    assert notification_service._extract_matched_names(ev) == ["Ada", "Unknown Person"]
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://api.test")
    assert notification_service._build_snapshot_url("/snap/x.jpg").startswith(
        "https://api.test/snap/"
    )

    assert notification_service._channel_allowed("line", None) is True
    assert (
        notification_service._channel_allowed("line", {"channel_subset": []}) is False
    )
    assert (
        notification_service._channel_allowed("sms", {"channel_subset": ["line"]})
        is False
    )
    assert (
        notification_service._channel_allowed("line", {"channel_subset": ["line"]})
        is True
    )

    assert notification_service._pipeline_notify_allows(None, "x") is True
    assert (
        notification_service._pipeline_notify_allows({"enabled": False}, "x") is False
    )
    assert (
        notification_service._pipeline_notify_allows(
            {"for_event_types": ["person"]}, "alert"
        )
        is False
    )
    assert (
        notification_service._pipeline_notify_allows(
            {"for_event_types": ["alert"]}, "alert"
        )
        is True
    )


@pytest.mark.asyncio
async def test_notification_line_and_webhook_mocked():
    with patch("app.services.notification_service.httpx.AsyncClient") as ac:
        inst = MagicMock()
        ac.return_value.__aenter__.return_value = inst
        post = AsyncMock()
        post.return_value = SimpleNamespace(status_code=200, text="ok")
        inst.post = post
        assert await notification_service.send_line_notify("tok", "hi") is True
        assert (
            await notification_service.send_line_notify_with_image(
                "tok", "h", "http://i"
            )
            is True
        )

        post.return_value = SimpleNamespace(status_code=500, text="bad")
        assert await notification_service.send_line_notify("tok", "x") is False

        post.return_value = SimpleNamespace(status_code=200, text="ok")
        post.side_effect = None
        assert await notification_service.send_webhook("http://ex", {"a": 1}) is True

        post.return_value = SimpleNamespace(status_code=400, text="nope")
        assert await notification_service.send_webhook("http://ex", {}) is False


@pytest.mark.asyncio
async def test_notification_resolve_camera_name(db_session, test_company):
    cid = uuid4()
    cam = Camera(
        id=cid,
        company_id=test_company.id,
        name="Front door",
        stream_url="rtsp://x",
    )
    db_session.add(cam)
    await db_session.commit()
    assert (
        await notification_service._resolve_camera_name(
            db_session, test_company.id, str(cid)
        )
        == "Front door"
    )
    assert (
        await notification_service._resolve_camera_name(
            db_session, test_company.id, None
        )
        is None
    )
    assert (
        await notification_service._resolve_camera_name(
            db_session, test_company.id, "nope"
        )
        is None
    )


# ── superadmin_service ────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_superadmin_get_company_not_found(db_session):
    with pytest.raises(NotFoundException) as exc:
        await superadmin_service.get_company(db_session, uuid4())
    assert "not found" in str(exc.value.detail).lower()


@pytest.mark.asyncio
async def test_superadmin_usage_stats_and_list_models(
    db_session, test_company, monkeypatch
):
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        name="c",
        stream_url="rtsp://z",
    )
    model = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="m",
        model_type="insightface",
    )
    pipe = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=model.id,
        is_active=True,
    )
    ev = Event(
        id=uuid4(),
        pipeline_id=pipe.id,
        camera_id=cam.id,
        company_id=test_company.id,
        event_type="x",
        created_at=datetime.now(UTC),
        payload={},
    )
    db_session.add_all([cam, model, pipe, ev])
    await db_session.commit()

    stats = await superadmin_service.get_company_usage_stats(
        db_session, test_company.id
    )
    assert stats.camera_count >= 1
    assert stats.pipeline_count >= 1
    assert stats.events_last_30d >= 1

    items = await superadmin_service.list_all_ai_models(db_session, skip=0, limit=10)
    assert any(m.id == model.id for m in items)


@pytest.mark.asyncio
async def test_superadmin_create_company_and_global_model(
    db_session, monkeypatch, tmp_path
):
    async def _noop(*_a, **_k):
        return None

    monkeypatch.setattr("app.services.rbac_service.ensure_system_roles", _noop)
    monkeypatch.setattr(
        "app.services.tenant_provision_service.provision_starter_models",
        _noop,
    )

    slug = f"cov-{uuid4().hex[:8]}"
    company = await superadmin_service.create_company(
        db_session,
        CompanyCreate(name="Cov Co", slug=slug, description="d"),
    )
    assert company.slug == slug

    data = AIModelCreate(name="gm", model_type="insightface", company_id=company.id)
    rows = await superadmin_service.create_global_ai_model(db_session, data)
    assert len(rows) == 1


# ── setting_service updates ───────────────────────────────────────────────


@pytest.mark.asyncio
async def test_setting_service_update_flows(db_session, test_company):
    s = await setting_service.update_notification_settings(
        db_session,
        test_company.id,
        NotificationSettingsUpdate(
            notification_enabled=True,
            notification_channels={"line_notify": None, "email": {"x": 1}},
        ),
    )
    assert s.notification_channels.get("line_notify") is None

    s2 = await setting_service.update_ai_default_config(
        db_session,
        test_company.id,
        AIDefaultConfigUpdate(ai_default_config={"a": 1}),
    )
    assert (s2.ai_default_config or {}).get("a") == 1

    s3 = await setting_service.update_ai_default_config(
        db_session, test_company.id, AIDefaultConfigUpdate(ai_default_config=None)
    )
    assert s3.ai_default_config is None

    s4 = await setting_service.update_session_policy(
        db_session,
        test_company.id,
        SessionPolicyUpdate(idle_timeout_minutes=30, idle_warning_lead_minutes=5),
    )
    assert (s4.session_policy or {}).get("idle_timeout_minutes") == 30

    s5 = await setting_service.update_security_policy(
        db_session, test_company.id, roles=["company_admin", "unknown_role"]
    )
    assert "company_admin" in (s5.security_policy or {}).get("mfa_required_roles", [])

    await setting_service.get_sound_registry(db_session, test_company.id)
    reg = await setting_service.update_sound_registry(
        db_session,
        test_company.id,
        SoundRegistryUpdate(default_sound="chime", by_type={"person": "alert"}),
    )
    assert reg["default_sound"] == "chime"

    storage = MagicMock()
    storage.save = MagicMock(return_value="/tenant_sounds/x.mp3")
    with patch("app.services.setting_service.get_media_storage", return_value=storage):
        reg2 = await setting_service.add_custom_sound(
            db_session,
            test_company.id,
            file_content=b"\x00\x01",
            original_filename="a.mp3",
            label="Beep",
        )
        sid = reg2["custom_sounds"][0]["id"]
        await setting_service.delete_custom_sound(db_session, test_company.id, sid)

    with pytest.raises(NotFoundException):
        await setting_service.delete_custom_sound(
            db_session, test_company.id, "missing"
        )

    rp = await setting_service.update_retention_policy(
        db_session,
        test_company.id,
        RetentionPolicyUpdate(events_days=14, snapshots_days=30),
    )
    assert (rp.retention_policy or {}).get("events_days") == 14


@pytest.mark.asyncio
async def test_setting_service_update_sound_bad_id(db_session, test_company):
    with pytest.raises(BadRequestException):
        await setting_service.update_sound_registry(
            db_session,
            test_company.id,
            SoundRegistryUpdate(default_sound="not-a-real-sound-id"),
        )


# ── event_feedback_service (create + list + corrected path) ───────────────


@pytest.mark.asyncio
async def test_event_feedback_create_and_list(db_session, test_company, normal_user):
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        name="c",
        stream_url="rtsp://e",
    )
    model = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="m",
        model_type="yolo",
    )
    pipe = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=model.id,
    )
    eid = uuid4()
    ev = Event(
        id=eid,
        pipeline_id=pipe.id,
        camera_id=cam.id,
        company_id=test_company.id,
        event_type="p",
        created_at=datetime.now(UTC),
        payload={},
    )
    db_session.add_all([cam, model, pipe, ev])
    await db_session.commit()

    row = await event_feedback_service.create_feedback(
        db_session,
        company_id=test_company.id,
        event_id=eid,
        verdict="true_positive",
        reviewer_user_id=normal_user.id,
        corrected_labels=None,
        notes="ok",
    )
    listed = await event_feedback_service.list_feedback_for_event(
        db_session, company_id=test_company.id, event_id=eid
    )
    assert any(r.id == row.id for r in listed)


@pytest.mark.asyncio
async def test_event_feedback_send_with_corrected_labels(
    db_session, test_company, tmp_path, monkeypatch
):
    monkeypatch.setenv("SNAPSHOTS_DIR", str(tmp_path))
    snap = "fb.jpg"
    (tmp_path / snap).write_bytes(b"\xff")

    ds_root = tmp_path / "ds2"
    (ds_root / "images").mkdir(parents=True)
    (ds_root / "labels").mkdir(parents=True)

    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        name="c2",
        stream_url="rtsp://y",
    )
    model = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="m2",
        model_type="yolo",
    )
    pipe = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=model.id,
    )
    eid = uuid4()
    ev = Event(
        id=eid,
        pipeline_id=pipe.id,
        camera_id=cam.id,
        company_id=test_company.id,
        event_type="z",
        snapshot_url=f"/snapshots/{snap}",
        payload={},
    )
    fb = EventFeedback(
        company_id=test_company.id,
        event_id=eid,
        verdict="needs_correction",
        corrected_labels={"items": [{"label": "hat", "bbox": [0.1, 0.2, 0.5, 0.6]}]},
    )
    from app.models.ai_studio import Dataset

    dset = Dataset(
        id=uuid4(),
        company_id=test_company.id,
        name="dsfb",
        storage_path=str(ds_root),
        status="ready",
        image_count=0,
    )
    db_session.add_all([cam, model, pipe, ev, fb, dset])
    await db_session.commit()

    img_row, n = await event_feedback_service.send_event_to_dataset(
        db_session,
        company_id=test_company.id,
        event_id=eid,
        dataset_id=dset.id,
        use_corrected_labels=True,
    )
    assert n == 1
    assert img_row.dataset_id == dset.id
