import json
import logging
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.dependencies import get_db, get_redis
from app.core.security import decode_access_token
from app.models.vision import Camera, Pipeline
from app.services.redis_service import RedisService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ws", tags=["WebSocket"])


async def _authenticate_ws(websocket: WebSocket) -> dict | None:
    token = websocket.query_params.get("token")
    if not token:
        return None
    return decode_access_token(token)


async def _verify_pipeline_access(
    pipeline_id: UUID, company_id: str | None
) -> bool:
    if company_id is None:
        return True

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


@router.websocket("/stream/{pipeline_id}")
async def stream_pipeline(
    websocket: WebSocket,
    pipeline_id: UUID,
):
    payload = await _authenticate_ws(websocket)
    if payload is None:
        await websocket.close(code=4001, reason="Authentication required")
        return

    company_id = payload.get("company_id")
    has_access = await _verify_pipeline_access(pipeline_id, company_id)
    if not has_access:
        await websocket.close(code=4003, reason="Access denied to this pipeline")
        return

    await websocket.accept()

    redis_client = None
    try:
        async for client in get_redis():
            redis_client = client
            break

        if redis_client is None:
            await websocket.close(code=4002, reason="Redis unavailable")
            return

        redis_svc = RedisService(redis_client)

        async for frame_data in redis_svc.subscribe_stream(str(pipeline_id)):
            try:
                await websocket.send_bytes(frame_data)
            except WebSocketDisconnect:
                break
    except WebSocketDisconnect:
        pass
    finally:
        if redis_client:
            await redis_client.aclose()


@router.websocket("/events")
async def stream_events(websocket: WebSocket):
    payload = await _authenticate_ws(websocket)
    if payload is None:
        await websocket.close(code=4001, reason="Authentication required")
        return

    company_id = payload.get("company_id")
    await websocket.accept()

    redis_client = None
    try:
        async for client in get_redis():
            redis_client = client
            break

        if redis_client is None:
            await websocket.close(code=4002, reason="Redis unavailable")
            return

        redis_svc = RedisService(redis_client)

        async for event_data in redis_svc.subscribe_events():
            try:
                event = json.loads(event_data)
                if company_id and event.get("company_id") != company_id:
                    continue
                await websocket.send_text(event_data)
            except WebSocketDisconnect:
                break
            except json.JSONDecodeError:
                continue
    except WebSocketDisconnect:
        pass
    finally:
        if redis_client:
            await redis_client.aclose()
