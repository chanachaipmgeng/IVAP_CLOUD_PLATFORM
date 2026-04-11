"""
Structured-logging middleware – emits JSON-formatted request/response logs
with request-id correlation, timing, and status-based log levels.
"""

import time
import logging

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from app.utils.logging import log_request, log_response, log_error

logger = logging.getLogger(__name__)


class StructuredLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.time()
        request_id = getattr(request.state, "request_id", None)

        log_request(
            request_id=request_id or "unknown",
            method=request.method,
            path=request.url.path,
            query_params=str(request.query_params) if request.query_params else None,
            client_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
        )

        try:
            response = await call_next(request)
            elapsed_ms = round((time.time() - start) * 1000, 2)

            log_response(
                request_id=request_id or "unknown",
                status_code=response.status_code,
                response_time_ms=elapsed_ms,
                path=request.url.path,
                method=request.method,
            )
            return response

        except Exception as exc:
            elapsed_ms = round((time.time() - start) * 1000, 2)
            log_error(
                request_id=request_id or "unknown",
                error=exc,
                path=request.url.path,
                method=request.method,
                response_time_ms=elapsed_ms,
            )
            raise
