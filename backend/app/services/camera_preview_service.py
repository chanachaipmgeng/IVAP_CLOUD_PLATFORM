import json
from uuid import UUID, uuid4

import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BadRequestException,
    ForbiddenException,
    NotFoundException,
)
from app.models.user import User, UserRole
from app.services import stream_credential_service
from app.services.redis_service import (
    CAMERA_PREVIEW_META_PREFIX,
    RedisService,
)


def _resolve_company_id(user: User, requested_company_id: UUID | None) -> UUID:
    if user.role == UserRole.SUPERADMIN:
        if requested_company_id is None:
            raise BadRequestException(detail="company_id is required for superadmin")
        return requested_company_id
    if user.company_id is None:
        raise ForbiddenException(detail="User has no company assigned")
    return user.company_id


def _meta_key(session_id: UUID) -> str:
    return f"{CAMERA_PREVIEW_META_PREFIX}{session_id}"


async def start_camera_preview(
    redis: aioredis.Redis,
    user: User,
    stream_url: str,
    protocol: str,
    company_id: UUID | None,
    *,
    db: AsyncSession | None = None,
    camera_id: UUID | None = None,
) -> UUID:
    if protocol.strip().lower() == "browser":
        raise BadRequestException(
            detail=(
                "Worker preview does not support browser cameras. "
                "Use the browser ingest page while logged in, then start a pipeline to view the feed."
            )
        )
    cid = _resolve_company_id(user, company_id)
    effective_url = stream_url
    if db is not None and camera_id is not None:
        effective_url = (
            await stream_credential_service.resolve_stream_url_with_credentials(
                db,
                company_id=cid,
                stream_url=stream_url,
                camera_id=camera_id,
            )
        )
    session_id = uuid4()
    meta = json.dumps({"company_id": str(cid)})
    await redis.set(_meta_key(session_id), meta.encode(), ex=600)

    task = json.dumps(
        {
            "action": "camera_preview_start",
            "preview_session_id": str(session_id),
            "stream_url": effective_url,
            "camera_protocol": protocol,
            "company_id": str(cid),
        }
    )
    await RedisService(redis).enqueue_task(task)
    return session_id


async def get_camera_preview_status(
    redis: aioredis.Redis,
    user: User,
    session_id: UUID,
    company_id: UUID | None,
) -> dict[str, str | None]:
    cid = _resolve_company_id(user, company_id)
    key = _meta_key(session_id)
    raw = await redis.get(key)
    if raw is None:
        raise NotFoundException(detail="Preview session not found or expired")

    data = json.loads(raw.decode() if isinstance(raw, bytes) else raw)
    if data.get("company_id") != str(cid):
        raise ForbiddenException(
            detail="Preview session does not belong to this company"
        )

    status = data.get("preview_status") or "active"
    return {
        "preview_session_id": str(session_id),
        "status": status,
        "preview_error": data.get("preview_error"),
    }


async def stop_camera_preview(
    redis: aioredis.Redis,
    user: User,
    session_id: UUID,
    company_id: UUID | None,
) -> None:
    cid = _resolve_company_id(user, company_id)
    key = _meta_key(session_id)
    raw = await redis.get(key)
    if raw is None:
        raise NotFoundException(detail="Preview session not found or expired")

    data = json.loads(raw.decode() if isinstance(raw, bytes) else raw)
    if data.get("company_id") != str(cid):
        raise ForbiddenException(
            detail="Preview session does not belong to this company"
        )

    await redis.delete(key)
    task = json.dumps(
        {
            "action": "camera_preview_stop",
            "preview_session_id": str(session_id),
        }
    )
    await RedisService(redis).enqueue_task(task)


async def verify_preview_session_for_ws(
    redis: aioredis.Redis,
    session_id: UUID,
    company_id: str | None,
    role: str | None,
) -> bool:
    raw = await redis.get(_meta_key(session_id))
    if raw is None:
        return False
    data = json.loads(raw.decode() if isinstance(raw, bytes) else raw)
    if role == UserRole.SUPERADMIN.value:
        return True
    if company_id is None:
        return False
    return data.get("company_id") == company_id
