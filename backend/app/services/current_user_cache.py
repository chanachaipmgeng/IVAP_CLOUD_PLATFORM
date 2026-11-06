"""Redis cache for ``get_current_user`` to cut repeated DB lookups per JWT ``sub``."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from uuid import UUID

import redis.asyncio as aioredis

from app.core.config import get_settings
from app.models.user import User

logger = logging.getLogger(__name__)

KEY_PREFIX = "ai_vision:current_user:"


def _cache_key(user_id: UUID) -> str:
    return f"{KEY_PREFIX}{user_id}"


def _serialize(user: User) -> str:
    payload = {
        "id": str(user.id),
        "company_id": str(user.company_id) if user.company_id else None,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "is_active": user.is_active,
        "mfa_enabled": bool(user.mfa_enabled),
        "hashed_password": user.hashed_password,
        "has_face_enrolled": user.face_embedding is not None,
        "created_at": user.created_at.isoformat(),
        "updated_at": user.updated_at.isoformat(),
    }
    return json.dumps(payload, separators=(",", ":"))


def _deserialize(raw: str) -> User | None:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    required = (
        "id",
        "email",
        "full_name",
        "role",
        "is_active",
        "hashed_password",
        "created_at",
        "updated_at",
    )
    if not all(k in data for k in required):
        return None
    try:
        uid = UUID(data["id"])
    except (ValueError, TypeError):
        return None
    cid_raw = data.get("company_id")
    company_id = UUID(cid_raw) if cid_raw else None
    try:
        created_at = datetime.fromisoformat(data["created_at"])
        updated_at = datetime.fromisoformat(data["updated_at"])
    except (ValueError, TypeError):
        return None
    u = User(
        id=uid,
        company_id=company_id,
        email=data["email"],
        full_name=data["full_name"],
        role=data["role"],
        is_active=bool(data["is_active"]),
        mfa_enabled=bool(data.get("mfa_enabled")),
        hashed_password=data["hashed_password"],
        created_at=created_at,
        updated_at=updated_at,
    )
    # ``UserResponse.from_user`` — ไม่เก็บ vector ใน Redis
    object.__setattr__(
        u, "_ai_vision_cached_face_enrolled", bool(data.get("has_face_enrolled"))
    )
    return u


async def get_cached_user(redis: aioredis.Redis, user_id: UUID) -> User | None:
    settings = get_settings()
    ttl = settings.CURRENT_USER_CACHE_TTL_SECONDS
    if ttl <= 0:
        return None
    try:
        raw = await redis.get(_cache_key(user_id))
    except Exception:
        logger.exception("current_user cache get failed")
        return None
    if raw is None:
        return None
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8")
    if not isinstance(raw, str):
        return None
    return _deserialize(raw)


async def set_cached_user(redis: aioredis.Redis, user: User) -> None:
    settings = get_settings()
    ttl = settings.CURRENT_USER_CACHE_TTL_SECONDS
    if ttl <= 0:
        return
    try:
        await redis.set(_cache_key(user.id), _serialize(user), ex=ttl)
    except Exception:
        logger.exception("current_user cache set failed")


async def invalidate_cached_user(redis: aioredis.Redis | None, user_id: UUID) -> None:
    if redis is None:
        return
    try:
        await redis.delete(_cache_key(user_id))
    except Exception:
        logger.exception("current_user cache invalidate failed")
