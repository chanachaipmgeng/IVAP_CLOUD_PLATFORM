"""Application rate limiter.

Uses a shared (Redis) storage backend so per-client limits are enforced
consistently across every API replica — an in-memory limiter would let each
process keep its own counters, so N replicas effectively multiply every limit
by N and `@limiter.limit(...)` stops protecting anything under horizontal scale.

The limit key prefers the authenticated subject (user id) over the network
address: behind a reverse proxy / NAT many users share one source IP, so an
IP-only key would throttle unrelated tenants together. Falls back to the real
client IP (first hop in ``X-Forwarded-For``) for unauthenticated requests.

If the storage backend is unreachable the limiter fails open
(``in_memory_fallback_enabled``) rather than turning every request into a 500.
"""

import logging

from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import get_settings
from app.core.security import decode_access_token

logger = logging.getLogger(__name__)


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return get_remote_address(request)


def rate_limit_key(request: Request) -> str:
    """Per-user when authenticated, else per real client IP."""
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        token = auth[len("Bearer ") :]
        try:
            payload = decode_access_token(token)
        except Exception:  # malformed token — fall through to IP keying
            payload = None
        if payload and payload.get("sub"):
            return f"user:{payload['sub']}"
    return f"ip:{_client_ip(request)}"


_settings = get_settings()

limiter = Limiter(
    key_func=rate_limit_key,
    storage_uri=_settings.RATELIMIT_STORAGE_URI or _settings.REDIS_URL,
    in_memory_fallback_enabled=_settings.RATELIMIT_IN_MEMORY_FALLBACK,
    headers_enabled=True,
)
