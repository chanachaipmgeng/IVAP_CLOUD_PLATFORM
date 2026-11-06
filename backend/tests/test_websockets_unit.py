"""Unit tests for app.api.v1.endpoints.websockets (auth, guards, handlers with mocks)."""

from __future__ import annotations

import asyncio
import json
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import WebSocketDisconnect

from app.api.v1.endpoints import websockets as ws
from app.models.tenant import Company
from app.models.user import User, UserRole
from app.models.vision import AIModel, Camera, Pipeline
from app.services.redis_service import camera_preview_latest_key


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


def _ws_app_state(redis=None):
    app = MagicMock()
    app.state = SimpleNamespace(redis=redis)
    return app


def _async_ws_mocks(**kwargs):
    """MagicMock WebSockets inherit truthy ``state.db`` — breaks get_db()."""
    m = MagicMock(spec=ws.WebSocket)
    m.app = kwargs.get("app", _ws_app_state(kwargs.get("redis")))
    m.state = SimpleNamespace()
    m.query_params = kwargs.get("query_params", MagicMock())
    m.close = AsyncMock()
    m.accept = AsyncMock()
    return m


@pytest.mark.asyncio
async def test_authenticate_ws_no_token():
    w = MagicMock(spec=ws.WebSocket)
    w.query_params = MagicMock()
    w.query_params.get = MagicMock(return_value=None)
    assert await ws._authenticate_ws(w) is None


@pytest.mark.asyncio
async def test_authenticate_ws_bad_token(monkeypatch):
    w = MagicMock(spec=ws.WebSocket)
    w.query_params.get = MagicMock(return_value="bad")
    monkeypatch.setattr(ws, "decode_access_token", MagicMock(return_value=None))
    assert await ws._authenticate_ws(w) is None


@pytest.mark.asyncio
async def test_authenticate_ws_revoked(monkeypatch):
    w = MagicMock(spec=ws.WebSocket)
    w.query_params.get = MagicMock(return_value="tok")
    pl = {"sub": "u1", "jti": "j1"}
    monkeypatch.setattr(ws, "decode_access_token", MagicMock(return_value=pl))
    fake_redis = MagicMock()
    w.app = _ws_app_state(fake_redis)

    async def _revoked(_r, _p):
        return True

    monkeypatch.setattr(
        "app.services.token_revocation_service.is_token_revoked",
        _revoked,
    )
    assert await ws._authenticate_ws(w) is None


@pytest.mark.asyncio
async def test_authenticate_ws_success_no_redis_check(monkeypatch):
    w = MagicMock(spec=ws.WebSocket)
    w.query_params.get = MagicMock(return_value="tok")
    pl = {"sub": "u1", "company_id": str(uuid4())}
    monkeypatch.setattr(ws, "decode_access_token", MagicMock(return_value=pl))
    w.app = _ws_app_state(redis=None)
    assert await ws._authenticate_ws(w) == pl


@pytest.mark.asyncio
async def test_authenticate_ws_success_with_fake_redis(monkeypatch):
    w = MagicMock(spec=ws.WebSocket)
    w.query_params.get = MagicMock(return_value="tok")
    pl = {"sub": "u1"}
    monkeypatch.setattr(ws, "decode_access_token", MagicMock(return_value=pl))
    w.app = _ws_app_state(redis=MagicMock())

    async def _ok(_r, _p):
        return False

    monkeypatch.setattr(
        "app.services.token_revocation_service.is_token_revoked",
        _ok,
    )
    assert await ws._authenticate_ws(w) == pl


@pytest.mark.asyncio
async def test_verify_pipeline_access_superadmin():
    w = MagicMock()
    assert await ws._verify_pipeline_access(w, uuid4(), None, role="superadmin") is True


@pytest.mark.asyncio
async def test_verify_pipeline_access_no_company():
    w = MagicMock()
    assert await ws._verify_pipeline_access(w, uuid4(), None, role="user") is False


@pytest.mark.asyncio
async def test_verify_pipeline_access_tenant_match(monkeypatch):
    import app.core.dependencies as deps

    monkeypatch.setattr(deps, "AsyncSessionLocal", TestSessionLocal)
    cid = uuid4()
    async with TestSessionLocal() as db:
        co = Company(
            id=cid,
            name="WCo",
            slug=f"wco-{uuid4().hex[:8]}",
            description="d",
        )
        db.add(co)
        cam = Camera(
            id=uuid4(),
            company_id=cid,
            name="C1",
            stream_url="rtsp://x",
            protocol="rtsp",
            is_active=True,
        )
        db.add(cam)
        am = AIModel(
            id=uuid4(),
            company_id=cid,
            name="m",
            model_type="yolo",
            file_path="p.pt",
        )
        db.add(am)
        await db.flush()
        pipe = Pipeline(
            id=uuid4(),
            company_id=cid,
            camera_id=cam.id,
            model_id=am.id,
            name="p",
            status="stopped",
        )
        db.add(pipe)
        await db.commit()

    w = MagicMock(spec=ws.WebSocket)
    w.state = SimpleNamespace()
    ok = await ws._verify_pipeline_access(w, pipe.id, str(cid), role="company_admin")
    assert ok is True

    bad = await ws._verify_pipeline_access(
        w, pipe.id, str(uuid4()), role="company_admin"
    )
    assert bad is False

    missing = await ws._verify_pipeline_access(w, uuid4(), str(cid), role="company_admin")
    assert missing is False


@pytest.mark.asyncio
async def test_verify_browser_feed_access():
    r = MagicMock()
    cid = str(uuid4())

    svc_inst = ws.RedisService(r)
    svc_inst.get_browser_feed_meta = AsyncMock(return_value=None)
    with patch.object(ws, "RedisService", return_value=svc_inst):
        assert await ws._verify_browser_feed_access(r, uuid4(), cid, "user") is False

    svc_inst.get_browser_feed_meta = AsyncMock(return_value={"company_id": cid})
    with patch.object(ws, "RedisService", return_value=svc_inst):
        assert await ws._verify_browser_feed_access(r, uuid4(), cid, "user") is True
        assert await ws._verify_browser_feed_access(r, uuid4(), None, "user") is False
        assert (
            await ws._verify_browser_feed_access(
                r, uuid4(), cid, UserRole.SUPERADMIN.value
            )
            is True
        )


class _RecordingWebSocket:
    def __init__(self, app, query_params=None):
        self.app = app
        self.state = SimpleNamespace()
        self.query_params = query_params or MagicMock()
        self.accepted = False
        self.closes: list[tuple[int, str | None]] = []
        self.sent_bytes: list[bytes] = []
        self.sent_text: list[str] = []
        self._recv_iter = iter([b"short", b"x" * 12])

    async def close(self, code=1000, reason=None):
        self.closes.append((code, reason))

    async def accept(self):
        self.accepted = True

    async def receive_bytes(self):
        try:
            return next(self._recv_iter)
        except StopIteration:
            raise WebSocketDisconnect()

    async def send_bytes(self, data):
        self.sent_bytes.append(data)

    async def send_text(self, text):
        self.sent_text.append(text)


async def _async_iter_from(items):
    for x in items:
        yield x


@pytest.mark.asyncio
async def test_browser_ingest_frames_auth_fail(monkeypatch):
    w = _async_ws_mocks()
    monkeypatch.setattr(ws, "_authenticate_ws", AsyncMock(return_value=None))
    await ws.browser_ingest_frames(w, uuid4())
    w.close.assert_awaited()


@pytest.mark.asyncio
async def test_browser_ingest_frames_no_redis(monkeypatch):
    w = _async_ws_mocks(app=_ws_app_state(None))
    monkeypatch.setattr(
        ws, "_authenticate_ws", AsyncMock(return_value={"company_id": "c1"})
    )
    await ws.browser_ingest_frames(w, uuid4())
    w.close.assert_awaited()


@pytest.mark.asyncio
async def test_browser_ingest_frames_denied_then_restore_ok(monkeypatch):
    redis = AsyncMock()
    redis.expire = AsyncMock(return_value=True)
    app = _ws_app_state(redis)
    feed = uuid4()

    call = {"n": 0}

    async def _verify(_r, _fid, _cid, _role):
        call["n"] += 1
        return call["n"] >= 2

    monkeypatch.setattr(
        ws, "_authenticate_ws", AsyncMock(return_value={"company_id": "c1"})
    )
    monkeypatch.setattr(ws, "_verify_browser_feed_access", _verify)
    monkeypatch.setattr(
        ws.camera_service,
        "restore_browser_feed_meta_if_missing",
        AsyncMock(),
    )

    w = _RecordingWebSocket(app)
    await ws.browser_ingest_frames(w, feed)
    assert w.accepted is True


@pytest.mark.asyncio
async def test_browser_ingest_frames_restore_exception_logged(monkeypatch, caplog):
    redis = MagicMock()
    app = _ws_app_state(redis)

    async def _never(*_a, **_k):
        return False

    async def _boom(*_a, **_k):
        raise RuntimeError("db")

    monkeypatch.setattr(
        ws, "_authenticate_ws", AsyncMock(return_value={"company_id": "c1"})
    )
    monkeypatch.setattr(ws, "_verify_browser_feed_access", _never)
    monkeypatch.setattr(
        ws.camera_service, "restore_browser_feed_meta_if_missing", _boom
    )
    w = _async_ws_mocks(app=app)
    with caplog.at_level(logging.ERROR):
        await ws.browser_ingest_frames(w, uuid4())
    w.close.assert_awaited()
    assert "browser-ingest" in caplog.text.lower()


@pytest.mark.asyncio
async def test_browser_ingest_frames_allowed(monkeypatch):
    redis = AsyncMock()
    redis.expire = AsyncMock(return_value=True)
    app = _ws_app_state(redis)
    monkeypatch.setattr(
        ws, "_authenticate_ws", AsyncMock(return_value={"company_id": "c1"})
    )
    monkeypatch.setattr(ws, "_verify_browser_feed_access", AsyncMock(return_value=True))
    monkeypatch.setattr(ws.RedisService, "refresh_browser_feed_meta_ttl", AsyncMock())
    monkeypatch.setattr(ws.RedisService, "push_browser_ingest_jpeg", AsyncMock())

    w = _RecordingWebSocket(app)
    await ws.browser_ingest_frames(w, uuid4())
    assert w.accepted is True


@pytest.mark.asyncio
async def test_stream_pipeline_paths(monkeypatch):
    redis = MagicMock()
    app = _ws_app_state(redis)
    pid = uuid4()

    w = _async_ws_mocks(app=app)
    monkeypatch.setattr(ws, "_authenticate_ws", AsyncMock(return_value=None))
    await ws.stream_pipeline(w, pid)
    w.close.assert_awaited()

    monkeypatch.setattr(
        ws,
        "_authenticate_ws",
        AsyncMock(return_value={"company_id": "x", "role": "user"}),
    )
    monkeypatch.setattr(ws, "_verify_pipeline_access", AsyncMock(return_value=False))
    await ws.stream_pipeline(w, pid)
    assert w.close.await_count >= 2

    async with TestSessionLocal() as db:
        co = Company(id=uuid4(), name="P", slug=f"p-{uuid4().hex[:8]}", description="")
        db.add(co)
        cam = Camera(
            id=uuid4(),
            company_id=co.id,
            name="c",
            stream_url="rtsp://z",
            protocol="rtsp",
            is_active=True,
        )
        db.add(cam)
        am = AIModel(
            id=uuid4(),
            company_id=co.id,
            name="m",
            model_type="yolo",
            file_path="w.pt",
        )
        db.add(am)
        await db.flush()
        pipe = Pipeline(
            id=uuid4(),
            company_id=co.id,
            camera_id=cam.id,
            model_id=am.id,
            status="stopped",
        )
        db.add(pipe)
        await db.commit()
        real_pid = pipe.id
        company_key = str(co.id)

    w_no_redis = _async_ws_mocks(app=_ws_app_state(None))
    monkeypatch.setattr(
        ws,
        "_authenticate_ws",
        AsyncMock(
            return_value={"company_id": company_key, "role": UserRole.USER.value}
        ),
    )
    monkeypatch.setattr(ws, "_verify_pipeline_access", AsyncMock(return_value=True))
    await ws.stream_pipeline(w_no_redis, real_pid)
    w_no_redis.close.assert_awaited_with(code=4002, reason="Redis unavailable")

    w3 = _RecordingWebSocket(_ws_app_state(redis))
    w3.query_params = MagicMock()
    w3.query_params.get = MagicMock(return_value=None)

    async def _one_meta(*_a, **_k):
        yield '{"d":1}'

    monkeypatch.setattr(
        ws,
        "_authenticate_ws",
        AsyncMock(
            return_value={"company_id": company_key, "role": UserRole.USER.value}
        ),
    )
    monkeypatch.setattr(ws, "_verify_pipeline_access", AsyncMock(return_value=True))

    with patch.object(
        ws.RedisService,
        "subscribe_stream_meta",
        new=_one_meta,
    ):
        with patch.object(
            ws.RedisService,
            "subscribe_stream",
            new=lambda *_a, **_k: _async_iter_from([]),
        ):
            await ws.stream_pipeline(w3, real_pid)
    assert w3.accepted is True


@pytest.mark.asyncio
async def test_stream_pipeline_send_bytes_disconnect(monkeypatch):
    redis = MagicMock()

    class _WDisconnectOnSend(_RecordingWebSocket):
        def __init__(self, app):
            super().__init__(app)
            self._n = 0

        async def send_bytes(self, data):
            self._n += 1
            self.sent_bytes.append(data)
            if self._n == 1:
                raise WebSocketDisconnect()

    w = _WDisconnectOnSend(_ws_app_state(redis))

    async def _frames(*_a, **_k):
        yield b"jpegdata"

    async def _hang_meta(*_a, **_k):
        await asyncio.sleep(10)
        if False:  # pragma: no cover
            yield ""

    monkeypatch.setattr(
        ws,
        "_authenticate_ws",
        AsyncMock(return_value={"company_id": str(uuid4()), "role": "superadmin"}),
    )
    monkeypatch.setattr(ws, "_verify_pipeline_access", AsyncMock(return_value=True))

    with patch.object(ws.RedisService, "subscribe_stream", new=_frames):
        with patch.object(ws.RedisService, "subscribe_stream_meta", new=_hang_meta):
            await asyncio.wait_for(ws.stream_pipeline(w, uuid4()), timeout=2.0)
    assert w.accepted


@pytest.mark.asyncio
async def test_stream_pipeline_send_bytes_runtime_error(monkeypatch):
    redis = MagicMock()

    class _WRuntime(_RecordingWebSocket):
        async def send_bytes(self, data):
            raise RuntimeError("closed")

    w = _WRuntime(_ws_app_state(redis))

    async def _frames(*_a, **_k):
        yield b"jpegdata"

    async def _hang_meta(*_a, **_k):
        await asyncio.sleep(10)
        if False:  # pragma: no cover
            yield ""

    monkeypatch.setattr(
        ws,
        "_authenticate_ws",
        AsyncMock(return_value={"company_id": str(uuid4()), "role": "superadmin"}),
    )
    monkeypatch.setattr(ws, "_verify_pipeline_access", AsyncMock(return_value=True))

    with patch.object(ws.RedisService, "subscribe_stream", new=_frames):
        with patch.object(ws.RedisService, "subscribe_stream_meta", new=_hang_meta):
            await asyncio.wait_for(ws.stream_pipeline(w, uuid4()), timeout=2.0)


@pytest.mark.asyncio
async def test_stream_pipeline_detections(monkeypatch):
    w = _async_ws_mocks()
    monkeypatch.setattr(ws, "_authenticate_ws", AsyncMock(return_value=None))
    await ws.stream_pipeline_detections(w, uuid4())
    w.close.assert_awaited()

    redis = MagicMock()
    w2 = _async_ws_mocks(app=_ws_app_state(redis))
    monkeypatch.setattr(
        ws, "_authenticate_ws",
        AsyncMock(return_value={"company_id": "c1", "role": "user"}),
    )
    monkeypatch.setattr(ws, "_verify_pipeline_access", AsyncMock(return_value=False))
    await ws.stream_pipeline_detections(w2, uuid4())

    w3 = _async_ws_mocks(app=_ws_app_state(None))
    monkeypatch.setattr(ws, "_verify_pipeline_access", AsyncMock(return_value=True))
    await ws.stream_pipeline_detections(w3, uuid4())
    w3.close.assert_awaited_with(code=4002, reason="Redis unavailable")

    sent = []

    class _WText:
        def __init__(self):
            self.app = _ws_app_state(redis)
            self._i = 0

        async def accept(self):
            pass

        async def send_text(self, t):
            sent.append(t)
            self._i += 1
            if self._i == 2:
                raise WebSocketDisconnect()

    async def _meta(*_a, **_k):
        yield '{"a":1}'
        yield '{"b":2}'

    w4 = _WText()
    monkeypatch.setattr(ws, "_verify_pipeline_access", AsyncMock(return_value=True))
    with patch.object(ws.RedisService, "subscribe_stream_meta", new=_meta):
        await ws.stream_pipeline_detections(w4, uuid4())
    assert len(sent) >= 1


@pytest.mark.asyncio
async def test_stream_camera_preview(monkeypatch):
    sid = uuid4()

    w = _async_ws_mocks()
    monkeypatch.setattr(ws, "_authenticate_ws", AsyncMock(return_value=None))
    await ws.stream_camera_preview(w, sid)
    w.close.assert_awaited()

    w2 = _async_ws_mocks(app=_ws_app_state(None))
    monkeypatch.setattr(
        ws, "_authenticate_ws", AsyncMock(return_value={"company_id": "c1"})
    )
    await ws.stream_camera_preview(w2, sid)
    w2.close.assert_awaited_with(code=4002, reason="Redis unavailable")

    w_denied = _async_ws_mocks(app=_ws_app_state(MagicMock()))
    monkeypatch.setattr(
        ws, "_authenticate_ws", AsyncMock(return_value={"company_id": "c1"})
    )
    monkeypatch.setattr(
        ws.camera_preview_service,
        "verify_preview_session_for_ws",
        AsyncMock(return_value=False),
    )
    await ws.stream_camera_preview(w_denied, sid)
    w_denied.close.assert_awaited_with(
        code=4003, reason="Invalid or expired preview session"
    )

    class _Pub:
        def __init__(self):
            self._done = False

        async def subscribe(self, _ch):
            return None

        async def listen(self):
            yield {"type": "subscribe", "data": None}
            yield {"type": "message", "data": b"frame2"}

        async def unsubscribe(self, _ch):
            return None

        async def close(self):
            return None

    redis_ok = MagicMock()
    redis_ok.pubsub = MagicMock(return_value=_Pub())

    sent = []

    class _CamWs:
        def __init__(self):
            self.app = _ws_app_state(redis_ok)
            self.query_params = MagicMock()

        async def accept(self):
            pass

        async def send_bytes(self, b):
            sent.append(b)

    w3 = _CamWs()
    monkeypatch.setattr(
        ws.camera_preview_service,
        "verify_preview_session_for_ws",
        AsyncMock(return_value=True),
    )
    latest_key = camera_preview_latest_key(str(sid))

    async def _get_side_effect(k, *a, **kw):
        if k == latest_key:
            return b"first"
        return None

    redis_ok.get = AsyncMock(side_effect=_get_side_effect)

    inst = ws.RedisService(redis_ok)

    async def _sub(_sid):
        yield b"subbed"

    inst.subscribe_camera_preview = _sub
    monkeypatch.setattr(ws, "RedisService", lambda _r: inst)
    monkeypatch.setattr(
        ws, "_authenticate_ws", AsyncMock(return_value={"company_id": "c1"})
    )
    await ws.stream_camera_preview(w3, sid)

    assert sent == [b"first", b"subbed"]


@pytest.mark.asyncio
async def test_stream_events_filters_and_json_skip(monkeypatch):
    redis = MagicMock()
    pid_same = str(uuid4())
    pid_other = str(uuid4())

    class _PubEv:
        async def subscribe(self, _ch):
            pass

        async def listen(self):
            yield {"type": "message", "data": "{bad"}
            yield {
                "type": "message",
                "data": json.dumps(
                    {"company_id": "other", "pipeline_id": pid_same}
                ),
            }
            yield {
                "type": "message",
                "data": json.dumps(
                    {
                        "company_id": "mine",
                        "pipeline_id": pid_other,
                    }
                ),
            }
            yield {
                "type": "message",
                "data": json.dumps(
                    {"company_id": "mine", "pipeline_id": pid_same, "x": 1}
                ),
            }

        async def unsubscribe(self, _ch):
            pass

        async def close(self):
            pass

    redis.pubsub = MagicMock(return_value=_PubEv())

    qp = MagicMock()
    qp.get = MagicMock(
        side_effect=lambda k, _d=None: pid_same if k == "pipeline_id" else None
    )
    w = _async_ws_mocks(app=_ws_app_state(redis), query_params=qp)

    out = []

    async def capture_send(t):
        out.append(t)
        if len(out) >= 1:
            raise WebSocketDisconnect()

    w.send_text = capture_send
    monkeypatch.setattr(
        ws,
        "_authenticate_ws",
        AsyncMock(
            return_value={
                "company_id": "mine",
                "role": UserRole.USER.value,
            }
        ),
    )

    await ws.stream_events(w)
    assert any("mine" in x for x in out)


@pytest.mark.asyncio
async def test_stream_training_log_superadmin(monkeypatch):
    redis = MagicMock()
    jid = uuid4()

    class _PubTr:
        async def subscribe(self, _ch):
            pass

        async def listen(self):
            yield {"type": "message", "data": "{bad"}
            yield {
                "type": "message",
                "data": json.dumps({"job_id": "other", "epoch": 1}),
            }
            yield {
                "type": "message",
                "data": json.dumps({"job_id": str(jid), "epoch": 2}),
            }

        async def unsubscribe(self, _ch):
            pass

        async def close(self):
            pass

    redis.pubsub = MagicMock(return_value=_PubTr())
    w = _async_ws_mocks(app=_ws_app_state(redis))
    sent = []

    async def cap(t):
        sent.append(t)
        raise WebSocketDisconnect()

    w.send_text = cap
    monkeypatch.setattr(
        ws,
        "_authenticate_ws",
        AsyncMock(
            return_value={"company_id": None, "role": UserRole.SUPERADMIN.value}
        ),
    )

    await ws.stream_training_log(w, jid)


@pytest.mark.asyncio
async def test_stream_training_log_tenant_forbidden(monkeypatch):
    import app.db.session as db_sess

    monkeypatch.setattr(db_sess, "AsyncSessionLocal", TestSessionLocal)
    redis = MagicMock()
    job_company = uuid4()
    async with TestSessionLocal() as db:
        co = Company(
            id=job_company,
            name="TJ",
            slug=f"tj-{uuid4().hex[:8]}",
            description="",
        )
        db.add(co)
        await db.commit()

    w = _async_ws_mocks(app=_ws_app_state(redis))
    monkeypatch.setattr(
        ws,
        "_authenticate_ws",
        AsyncMock(
            return_value={
                "company_id": str(uuid4()),
                "role": UserRole.USER.value,
            }
        ),
    )
    from app.models.ai_studio import TrainingJob

    async with TestSessionLocal() as db:
        job = TrainingJob(id=uuid4(), company_id=job_company)
        db.add(job)
        await db.commit()
        jid = job.id

    await ws.stream_training_log(w, jid)
    w.close.assert_awaited_with(code=4003, reason="forbidden")


@pytest.mark.asyncio
async def test_stream_pipeline_status(monkeypatch):
    redis = MagicMock()

    class _PubSt:
        async def subscribe(self, _ch):
            pass

        async def listen(self):
            yield {"type": "message", "data": "not-json"}
            yield {
                "type": "message",
                "data": json.dumps({"company_id": "a", "pipeline_id": "b"}),
            }
            yield {
                "type": "message",
                "data": json.dumps(
                    {"company_id": "match-co", "pipeline_id": str(uuid4())}
                ),
            }

        async def unsubscribe(self, _ch):
            pass

        async def close(self):
            pass

    redis.pubsub = MagicMock(return_value=_PubSt())
    qp = MagicMock()
    qp.get = MagicMock(return_value=None)
    w = _async_ws_mocks(app=_ws_app_state(redis))
    w.query_params = qp
    async def send_text(_t):
        raise WebSocketDisconnect()

    w.send_text = send_text

    monkeypatch.setattr(
        ws,
        "_authenticate_ws",
        AsyncMock(return_value={"company_id": "match-co", "role": "user"}),
    )

    await ws.stream_pipeline_status(w)


@pytest.mark.asyncio
async def test_stream_events_outer_disconnect_from_subscribe(monkeypatch):
    """Outer ``except WebSocketDisconnect`` on subscribe_events exit."""

    class _DisconnectIter:
        def __aiter__(self):
            return self

        async def __anext__(self):
            raise WebSocketDisconnect()

    class _PubEv:
        async def subscribe(self, _ch):
            pass

        def listen(self):
            return _DisconnectIter()

        async def unsubscribe(self, _ch):
            pass

        async def close(self):
            pass

    redis = MagicMock()
    redis.pubsub = MagicMock(return_value=_PubEv())

    w = _async_ws_mocks(app=_ws_app_state(redis))
    w.query_params = MagicMock()
    monkeypatch.setattr(
        ws,
        "_authenticate_ws",
        AsyncMock(return_value={"company_id": "c1", "role": UserRole.USER.value}),
    )

    await ws.stream_events(w)


@pytest.mark.asyncio
async def test_stream_pipeline_status_outer_disconnect_from_subscribe(monkeypatch):
    class _DisconnectIter:
        def __aiter__(self):
            return self

        async def __anext__(self):
            raise WebSocketDisconnect()

    class _PubSt:
        async def subscribe(self, _ch):
            pass

        def listen(self):
            return _DisconnectIter()

        async def unsubscribe(self, _ch):
            pass

        async def close(self):
            pass

    redis = MagicMock()
    redis.pubsub = MagicMock(return_value=_PubSt())
    w = _async_ws_mocks(app=_ws_app_state(redis))
    w.query_params = MagicMock()
    monkeypatch.setattr(
        ws, "_authenticate_ws", AsyncMock(return_value={"company_id": "c1"})
    )

    await ws.stream_pipeline_status(w)
