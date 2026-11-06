"""Idempotency-Key middleware.

Protects mutating requests (POST/PUT/PATCH/DELETE) carrying an ``Idempotency-Key``
header against duplicate side effects (double-clicks, client retries). The first
response for a given (caller, method, path, key) is cached in Redis; subsequent
requests with the same key replay that stored response instead of re-running the
handler.

Scope: opt-in per request (no header → normal behaviour). Only successful (2xx)
responses are cached, and only when reasonably small.
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp

logger = logging.getLogger(__name__)

_MUTATING = {"POST", "PUT", "PATCH", "DELETE"}
_HEADER = "idempotency-key"
_TTL_SECONDS = 24 * 3600
_MAX_CACHE_BYTES = 1_000_000  # don't cache large bodies (e.g. file downloads)


class IdempotencyMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp):
        super().__init__(app)

    def _redis(self, request: Request):
        return getattr(request.app.state, "redis", None)

    @staticmethod
    def _cache_key(request: Request, idem_key: str) -> str:
        # Scope per caller (auth token) so keys can't collide across tenants.
        auth = request.headers.get("authorization", "")
        raw = f"{auth}|{request.method}|{request.url.path}|{idem_key}"
        digest = hashlib.sha256(raw.encode()).hexdigest()
        return f"ivap:idem:{digest}"

    async def dispatch(self, request: Request, call_next):
        idem_key = request.headers.get(_HEADER)
        redis = self._redis(request)
        if request.method not in _MUTATING or not idem_key or redis is None:
            return await call_next(request)

        cache_key = self._cache_key(request, idem_key)
        lock_key = f"{cache_key}:lock"

        cached = await self._get_cached(redis, cache_key)
        if cached is not None:
            return cached

        # First-writer wins; a concurrent duplicate gets 409 rather than racing.
        try:
            acquired = await redis.set(lock_key, b"1", nx=True, ex=60)
        except Exception:
            acquired = True  # fail-open: never block the request on a Redis blip
        if not acquired:
            # Re-check in case the in-flight request finished meanwhile.
            cached = await self._get_cached(redis, cache_key)
            if cached is not None:
                return cached
            return JSONResponse(
                status_code=409,
                content={
                    "detail": "A request with this Idempotency-Key is in progress"
                },
            )

        response = await call_next(request)
        body = b"".join([chunk async for chunk in response.body_iterator])

        if 200 <= response.status_code < 300 and len(body) <= _MAX_CACHE_BYTES:
            try:
                await redis.set(
                    cache_key,
                    json.dumps(
                        {
                            "status": response.status_code,
                            "media_type": response.media_type,
                            "body": base64.b64encode(body).decode(),
                        }
                    ),
                    ex=_TTL_SECONDS,
                )
            except Exception:
                logger.warning("idempotency: failed to cache response", exc_info=True)
        try:
            await redis.delete(lock_key)
        except Exception:
            pass

        return Response(
            content=body,
            status_code=response.status_code,
            headers=dict(response.headers),
            media_type=response.media_type,
        )

    async def _get_cached(self, redis, cache_key: str) -> Response | None:
        try:
            raw = await redis.get(cache_key)
        except Exception:
            return None
        if not raw:
            return None
        if isinstance(raw, bytes):
            raw = raw.decode()
        try:
            data = json.loads(raw)
            body = base64.b64decode(data["body"])
        except Exception:
            return None
        resp = Response(
            content=body,
            status_code=data.get("status", 200),
            media_type=data.get("media_type"),
        )
        resp.headers["Idempotency-Replayed"] = "true"
        return resp
