"""Redis-backed JWT revocation: per-token denylist (``jti``) + per-user cutoff.

Two mechanisms, both TTL-bounded so Redis never accumulates stale keys:

* ``jti`` denylist — revokes a single token (logout, refresh-token rotation).
  Key expires together with the token itself.
* per-user cutoff — a timestamp; any token *issued before* it is rejected.
  Used for "revoke every session" events (password change, user deactivation,
  refresh-token reuse detection). Expires after the longest possible token
  lifetime, at which point every pre-cutoff token has expired anyway.

Redis failures fail-open (log + allow): Redis is a hard dependency gated by
``/readyz``, and a transient blip must not 401 every authenticated request.
"""

from __future__ import annotations

import logging
import time

import redis.asyncio as aioredis

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_JTI_KEY = "ivap:auth:revoked:jti:{jti}"
_USER_CUTOFF_KEY = "ivap:auth:revoked:user:{user_id}"


def _max_token_ttl_seconds() -> int:
    settings = get_settings()
    return max(
        settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


async def revoke_jti(
    redis: aioredis.Redis, jti: str, *, ttl_seconds: int | None = None
) -> None:
    """Deny-list a single ``jti`` for ``ttl_seconds`` (default: max token TTL)."""
    if not jti:
        return
    ttl = ttl_seconds if ttl_seconds is not None else _max_token_ttl_seconds()
    if ttl <= 0:
        return
    try:
        await redis.set(_JTI_KEY.format(jti=jti), "1", ex=int(ttl) + 60)
    except Exception:
        logger.exception("Failed to revoke token jti=%s", jti)


async def revoke_token(redis: aioredis.Redis, payload: dict) -> None:
    """Deny-list a single decoded token until it would have expired anyway."""
    jti = payload.get("jti")
    if not jti:
        return
    ttl = int(payload.get("exp", 0)) - int(time.time())
    if ttl <= 0:
        return
    await revoke_jti(redis, jti, ttl_seconds=ttl)


async def revoke_all_for_user(redis: aioredis.Redis, user_id) -> None:
    """Invalidate every token issued to ``user_id`` before this moment."""
    try:
        await redis.set(
            _USER_CUTOFF_KEY.format(user_id=user_id),
            str(int(time.time())),
            ex=_max_token_ttl_seconds(),
        )
    except Exception:
        logger.exception("Failed to set revocation cutoff for user=%s", user_id)


async def is_token_revoked(redis: aioredis.Redis, payload: dict) -> bool:
    jti = payload.get("jti")
    sub = payload.get("sub")
    try:
        if jti and await redis.get(_JTI_KEY.format(jti=jti)):
            return True
        raw = await redis.get(_USER_CUTOFF_KEY.format(user_id=sub)) if sub else None
    except Exception:
        logger.exception("Token revocation check failed — allowing token")
        return False
    if raw is None:
        return False
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8", errors="replace")
    try:
        cutoff = int(raw)
    except (TypeError, ValueError):
        return True
    iat = payload.get("iat")
    if iat is None:
        # Legacy token without iat: cannot prove it postdates the cutoff.
        return True
    try:
        return int(iat) < cutoff
    except (TypeError, ValueError):
        return True
