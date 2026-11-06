"""Active JWT session registry (Redis) for per-device list/revoke.

Sessions are keyed by access-token ``jti``. Revocation reuses the JWT denylist
in :mod:`token_revocation_service`. Redis failures fail-open for register/list
(same posture as revocation checks) so a blip does not break login.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any
from uuid import UUID

import redis.asyncio as aioredis
from fastapi import Request

from app.core.config import get_settings
from app.services import token_revocation_service

logger = logging.getLogger(__name__)

_SESSION_KEY = "ivap:auth:session:{user_id}:{jti}"
_SESSION_SCAN = "ivap:auth:session:{user_id}:*"


def _session_ttl_seconds() -> int:
    settings = get_settings()
    return max(
        settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


def _client_meta(request: Request | None) -> dict[str, str | None]:
    if request is None:
        return {"ip": None, "user_agent": None, "device": None}
    ua = request.headers.get("user-agent")
    forwarded = request.headers.get("x-forwarded-for")
    ip = (forwarded.split(",")[0].strip() if forwarded else None) or (
        request.client.host if request.client else None
    )
    device = None
    if ua:
        lower = ua.lower()
        if "mobile" in lower or "android" in lower or "iphone" in lower:
            device = "mobile"
        elif "tablet" in lower or "ipad" in lower:
            device = "tablet"
        else:
            device = "desktop"
    return {"ip": ip, "user_agent": ua, "device": device}


async def register_session(
    redis: aioredis.Redis,
    user_id: UUID | str,
    payload: dict[str, Any],
    *,
    request: Request | None = None,
) -> None:
    jti = payload.get("jti")
    if not jti:
        return
    meta = _client_meta(request)
    record = {
        "jti": jti,
        "typ": payload.get("typ") or "access",
        "created_at": int(payload.get("iat") or time.time()),
        "ip": meta["ip"],
        "user_agent": meta["user_agent"],
        "device": meta["device"],
    }
    key = _SESSION_KEY.format(user_id=user_id, jti=jti)
    try:
        await redis.set(key, json.dumps(record), ex=_session_ttl_seconds())
    except Exception:
        logger.exception("Failed to register session jti=%s", jti)


async def list_sessions(
    redis: aioredis.Redis, user_id: UUID | str
) -> list[dict[str, Any]]:
    pattern = _SESSION_SCAN.format(user_id=user_id)
    out: list[dict[str, Any]] = []
    try:
        async for key in redis.scan_iter(match=pattern):
            raw = await redis.get(key)
            if raw is None:
                continue
            if isinstance(raw, (bytes, bytearray)):
                raw = raw.decode("utf-8", errors="replace")
            try:
                out.append(json.loads(raw))
            except json.JSONDecodeError:
                continue
    except Exception:
        logger.exception("Failed to list sessions for user=%s", user_id)
        return []
    out.sort(key=lambda r: int(r.get("created_at") or 0), reverse=True)
    return out


async def revoke_session(
    redis: aioredis.Redis,
    user_id: UUID | str,
    jti: str,
    *,
    ttl_seconds: int | None = None,
) -> bool:
    """Deny-list one ``jti`` and drop its registry entry. Returns True if found."""
    key = _SESSION_KEY.format(user_id=user_id, jti=jti)
    existed = False
    try:
        existed = await redis.get(key) is not None
        await redis.delete(key)
    except Exception:
        logger.exception("Failed to delete session key jti=%s", jti)
    ttl = ttl_seconds if ttl_seconds is not None else _session_ttl_seconds()
    await token_revocation_service.revoke_jti(redis, jti, ttl_seconds=ttl)
    return existed


async def revoke_all_sessions(redis: aioredis.Redis, user_id: UUID | str) -> int:
    """Revoke every registered session + set per-user cutoff."""
    pattern = _SESSION_SCAN.format(user_id=user_id)
    count = 0
    try:
        async for key in redis.scan_iter(match=pattern):
            raw = await redis.get(key)
            jti = None
            if raw is not None:
                if isinstance(raw, (bytes, bytearray)):
                    raw = raw.decode("utf-8", errors="replace")
                try:
                    jti = json.loads(raw).get("jti")
                except json.JSONDecodeError:
                    jti = None
            await redis.delete(key)
            if jti:
                await token_revocation_service.revoke_jti(
                    redis, jti, ttl_seconds=_session_ttl_seconds()
                )
            count += 1
    except Exception:
        logger.exception("Failed sweeping sessions for user=%s", user_id)
    await token_revocation_service.revoke_all_for_user(redis, user_id)
    return count
