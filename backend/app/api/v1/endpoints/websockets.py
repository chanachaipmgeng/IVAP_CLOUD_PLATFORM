import asyncio
import contextlib
import json
import logging
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.dependencies import get_db
from app.core.security import decode_access_token
from app.models.user import UserRole
from app.models.vision import Pipeline
from app.services import camera_preview_service, camera_service
from app.services.redis_service import RedisService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ws", tags=["WebSocket"])


async def _authenticate_ws(websocket: WebSocket) -> dict | None:
    token = websocket.query_params.get("token")
    if not token:
        return None
    return decode_access_token(token)


async def _verify_pipeline_access(
    pipeline_id: UUID, company_id: str | None, role: str | None = None
) -> bool:
    if role == "superadmin":
        return True

    if company_id is None:
        return False

    async for db in get_db():
        result = await db.execute(
            select(Pipeline)
            .options(selectinload(Pipeline.camera))
            .where(Pipeline.id == pipeline_id)
        )
        pipeline = result.scalar_one_or_none()
        if pipeline is None:
            return False
        return str(pipeline.camera.company_id) == company_id

    return False


async def _verify_browser_feed_access(
    redis_client, feed_id: UUID, company_id: str | None, role: str | None
) -> bool:
    svc = RedisService(redis_client)
    meta = await svc.get_browser_feed_meta(str(feed_id))
    if meta is None:
        return False
    if role == UserRole.SUPERADMIN.value:
        return True
    if company_id is None:
        return False
    return str(meta.get("company_id")) == str(company_id)


@router.websocket("/browser-ingest/{feed_id}")
async def browser_ingest_frames(websocket: WebSocket, feed_id: UUID):
    """Receive JPEG bytes from mobile/webcam; push to Redis list for the inference worker."""
    payload = await _authenticate_ws(websocket)
    if payload is None:
        await websocket.close(code=4001, reason="Authentication required")
        return

    company_id = payload.get("company_id")
    role = payload.get("role")

    redis_client = getattr(websocket.app.state, "redis", None)
    if redis_client is None:
        await websocket.close(code=4002, reason="Redis unavailable")
        return

    allowed = await _verify_browser_feed_access(
        redis_client, feed_id, company_id, role
    )
    if not allowed:
        try:
            async for db in get_db():
                await camera_service.restore_browser_feed_meta_if_missing(
                    db, redis_client, str(feed_id), company_id, role
                )
                break
        except Exception:
            logger.exception("browser-ingest: failed to restore feed meta from DB")
        allowed = await _verify_browser_feed_access(
            redis_client, feed_id, company_id, role
        )
    if not allowed:
        await websocket.close(code=4003, reason="Invalid or unknown browser feed")
        return

    await websocket.accept()

    redis_svc = RedisService(redis_client)
    await redis_svc.refresh_browser_feed_meta_ttl(str(feed_id))
    fid = str(feed_id)

    try:
        while True:
            data = await websocket.receive_bytes()
            if len(data) < 10:
                continue
            await redis_svc.push_browser_ingest_jpeg(fid, data)
    except WebSocketDisconnect:
        pass


@router.websocket("/stream/{pipeline_id}")
async def stream_pipeline(
    websocket: WebSocket,
    pipeline_id: UUID,
):
    """Live JPEG frames plus optional JSON detection metadata on the same socket.

    Binary messages are video frames; text messages are normalized bbox overlay
    payloads from ``ai_vision:stream_meta:{pipeline_id}`` (when the pipeline runs
    with ``ai_config.bbox_overlay``). Legacy clients may still use
    ``/detections/{pipeline_id}`` for metadata-only streaming.
    """
    payload = await _authenticate_ws(websocket)
    if payload is None:
        await websocket.close(code=4001, reason="Authentication required")
        return

    company_id = payload.get("company_id")
    role = payload.get("role")
    has_access = await _verify_pipeline_access(pipeline_id, company_id, role)
    if not has_access:
        await websocket.close(code=4003, reason="Access denied to this pipeline")
        return

    await websocket.accept()

    redis_client = getattr(websocket.app.state, "redis", None)
    if redis_client is None:
        await websocket.close(code=4002, reason="Redis unavailable")
        return

    redis_svc = RedisService(redis_client)
    pid = str(pipeline_id)

    async def forward_frames() -> None:
        """Forward only the latest JPEG when the client falls behind (coalesce)."""
        latest: bytes | None = None
        pending = asyncio.Event()

        async def reader() -> None:
            nonlocal latest
            async for frame_data in redis_svc.subscribe_stream(pid):
                latest = frame_data
                pending.set()

        async def writer() -> None:
            while True:
                await pending.wait()
                pending.clear()
                if latest is None:
                    continue
                data = latest
                try:
                    await websocket.send_bytes(data)
                except WebSocketDisconnect:
                    return
                except RuntimeError:
                    return

        reader_task = asyncio.create_task(reader())
        try:
            await writer()
        finally:
            reader_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await reader_task

    async def forward_meta() -> None:
        async for meta_json in redis_svc.subscribe_stream_meta(pid):
            await websocket.send_text(meta_json)

    frame_task = asyncio.create_task(forward_frames())
    meta_task = asyncio.create_task(forward_meta())
    try:
        await asyncio.wait(
            {frame_task, meta_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
    except WebSocketDisconnect:
        pass
    finally:
        for task in (frame_task, meta_task):
            if not task.done():
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task


@router.websocket("/detections/{pipeline_id}")
async def stream_pipeline_detections(
    websocket: WebSocket,
    pipeline_id: UUID,
):
    """Per-frame detection metadata for the smooth client-rendered bbox overlay.

    Same tenant guard as ``/stream/{pipeline_id}``. Forwards the JSON payload the
    worker publishes on ``ai_vision:stream_meta:{pipeline_id}`` (normalized,
    stable-id boxes) so the browser can animate boxes growing/shrinking with each
    tracked object on top of the video canvas.
    """
    payload = await _authenticate_ws(websocket)
    if payload is None:
        await websocket.close(code=4001, reason="Authentication required")
        return

    company_id = payload.get("company_id")
    role = payload.get("role")
    has_access = await _verify_pipeline_access(pipeline_id, company_id, role)
    if not has_access:
        await websocket.close(code=4003, reason="Access denied to this pipeline")
        return

    redis_client = getattr(websocket.app.state, "redis", None)
    if redis_client is None:
        await websocket.close(code=4002, reason="Redis unavailable")
        return

    await websocket.accept()

    try:
        redis_svc = RedisService(redis_client)
        async for meta_json in redis_svc.subscribe_stream_meta(str(pipeline_id)):
            try:
                await websocket.send_text(meta_json)
            except WebSocketDisconnect:
                break
    except WebSocketDisconnect:
        pass


@router.websocket("/camera-preview/{session_id}")
async def stream_camera_preview(
    websocket: WebSocket,
    session_id: UUID,
):
    """Live JPEG frames for camera registration preview (worker → Redis → here)."""
    payload = await _authenticate_ws(websocket)
    if payload is None:
        await websocket.close(code=4001, reason="Authentication required")
        return

    company_id = payload.get("company_id")
    role = payload.get("role")

    redis_client = getattr(websocket.app.state, "redis", None)
    if redis_client is None:
        await websocket.close(code=4002, reason="Redis unavailable")
        return

    allowed = await camera_preview_service.verify_preview_session_for_ws(
        redis_client, session_id, company_id, role
    )
    if not allowed:
        # #region agent log
        import json as _json, time as _time
        try:
            with open("debug-f34158.log", "a", encoding="utf-8") as _f:
                _f.write(_json.dumps({"sessionId": "f34158", "location": "websockets.py:stream_camera_preview", "message": "WS rejected session", "data": {"session_id": str(session_id), "company_id": company_id, "role": role}, "timestamp": int(_time.time() * 1000), "hypothesisId": "C", "runId": "pre-fix"}) + "\n")
        except OSError:
            pass
        # #endregion
        await websocket.close(code=4003, reason="Invalid or expired preview session")
        return

    await websocket.accept()
    # #region agent log
    import json as _json, time as _time
    try:
        with open("debug-f34158.log", "a", encoding="utf-8") as _f:
            _f.write(_json.dumps({"sessionId": "f34158", "location": "websockets.py:stream_camera_preview", "message": "WS accepted", "data": {"session_id": str(session_id)}, "timestamp": int(_time.time() * 1000), "hypothesisId": "D", "runId": "pre-fix"}) + "\n")
    except OSError:
        pass
    # #endregion

    try:
        redis_svc = RedisService(redis_client)
        from app.services.redis_service import camera_preview_latest_key

        latest = await redis_client.get(camera_preview_latest_key(str(session_id)))
        if latest:
            try:
                await websocket.send_bytes(latest)
                # #region agent log
                try:
                    with open("debug-f34158.log", "a", encoding="utf-8") as _f:
                        _f.write(_json.dumps({"sessionId": "f34158", "location": "websockets.py:stream_camera_preview", "message": "sent cached latest frame", "data": {"session_id": str(session_id), "frame_bytes": len(latest)}, "timestamp": int(_time.time() * 1000), "hypothesisId": "F", "runId": "post-fix"}) + "\n")
                except OSError:
                    pass
                # #endregion
            except WebSocketDisconnect:
                return

        _preview_frames_sent = 0
        async for frame_data in redis_svc.subscribe_camera_preview(str(session_id)):
            try:
                _preview_frames_sent += 1
                if _preview_frames_sent == 1:
                    # #region agent log
                    try:
                        with open("debug-f34158.log", "a", encoding="utf-8") as _f:
                            _f.write(_json.dumps({"sessionId": "f34158", "location": "websockets.py:stream_camera_preview", "message": "first frame forwarded", "data": {"session_id": str(session_id), "frame_bytes": len(frame_data)}, "timestamp": int(_time.time() * 1000), "hypothesisId": "B", "runId": "pre-fix"}) + "\n")
                    except OSError:
                        pass
                    # #endregion
                await websocket.send_bytes(frame_data)
            except WebSocketDisconnect:
                break
    except WebSocketDisconnect:
        pass


@router.websocket("/events")
async def stream_events(websocket: WebSocket):
    payload = await _authenticate_ws(websocket)
    if payload is None:
        await websocket.close(code=4001, reason="Authentication required")
        return

    company_id = payload.get("company_id")
    pipeline_id = websocket.query_params.get("pipeline_id")

    # ✅ ตรวจ Redis ก่อน accept() — เหมือนกับ /ws/stream/ และ /ws/camera-preview/
    redis_client = getattr(websocket.app.state, "redis", None)
    if redis_client is None:
        await websocket.close(code=4002, reason="Redis unavailable")
        return

    await websocket.accept()

    try:
        redis_svc = RedisService(redis_client)
        async for event_data in redis_svc.subscribe_events():
            try:
                event = json.loads(event_data)

                # ข้อความควบคุม pipeline (PIPELINE_*) ต้องใส่ company_id ให้ตรง tenant — ไม่ใส่จะถูกกรองทิ้ง
                if company_id and event.get("company_id") != company_id:
                    continue

                if pipeline_id and str(event.get("pipeline_id")) != str(pipeline_id):
                    continue

                await websocket.send_text(event_data)

            except WebSocketDisconnect:
                break
            except json.JSONDecodeError:
                continue
    except WebSocketDisconnect:
        pass


@router.websocket("/training-log/{job_id}")
async def stream_training_log(websocket: WebSocket, job_id: UUID):
    """Phase 2.2 — live tail of training events for ``job_id`` (epoch / completed / failed)."""
    payload = await _authenticate_ws(websocket)
    if payload is None:
        await websocket.close(code=4001, reason="Authentication required")
        return

    company_id = payload.get("company_id")
    role = payload.get("role")

    redis_client = getattr(websocket.app.state, "redis", None)
    if redis_client is None:
        await websocket.close(code=4002, reason="Redis unavailable")
        return

    # Tenant guard: only owners may tail the log
    if role != UserRole.SUPERADMIN.value:
        from app.db.session import AsyncSessionLocal
        from app.models.ai_studio import TrainingJob
        from sqlalchemy import select
        async with AsyncSessionLocal() as db:
            row = (await db.execute(select(TrainingJob).where(TrainingJob.id == job_id))).scalar_one_or_none()
        if row is None or str(row.company_id) != str(company_id):
            await websocket.close(code=4003, reason="forbidden")
            return

    await websocket.accept()
    try:
        redis_svc = RedisService(redis_client)
        async for evt_data in redis_svc.subscribe_training_log():
            try:
                evt = json.loads(evt_data)
                if str(evt.get("job_id")) != str(job_id):
                    continue
                await websocket.send_text(evt_data)
            except WebSocketDisconnect:
                break
            except json.JSONDecodeError:
                continue
    except WebSocketDisconnect:
        pass


@router.websocket("/pipeline-status")
async def stream_pipeline_status(websocket: WebSocket):
    """
    Dedicated channel for pipeline health/status updates.
    Replaces relying on main /events channel to reduce load on clients.
    """
    payload = await _authenticate_ws(websocket)
    if payload is None:
        await websocket.close(code=4001, reason="Authentication required")
        return

    company_id = payload.get("company_id")
    pipeline_id = websocket.query_params.get("pipeline_id")

    redis_client = getattr(websocket.app.state, "redis", None)
    if redis_client is None:
        await websocket.close(code=4002, reason="Redis unavailable")
        return

    await websocket.accept()

    try:
        redis_svc = RedisService(redis_client)
        async for status_data in redis_svc.subscribe_pipeline_status():
            try:
                status_event = json.loads(status_data)

                # Filter by company_id
                if company_id and status_event.get("company_id") != str(company_id):
                    continue

                # Filter by pipeline_id if provided
                if pipeline_id and str(status_event.get("pipeline_id")) != str(pipeline_id):
                    continue

                await websocket.send_text(status_data)

            except WebSocketDisconnect:
                break
            except json.JSONDecodeError:
                continue
    except WebSocketDisconnect:
        pass

