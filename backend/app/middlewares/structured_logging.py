"""
Structured-logging middleware – emits JSON-formatted request/response logs
with request-id correlation, timing, and status-based log levels.
"""

import logging
import time

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.tracing import current_trace_id
from app.utils.logging import log_error, log_request, log_response

logger = logging.getLogger(__name__)


class StructuredLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.time()
        request_id = getattr(request.state, "request_id", None)
        # Present only when OTEL tracing is active; lets a log line link to its trace.
        trace_id = current_trace_id()

        log_request(
            request_id=request_id or "unknown",
            method=request.method,
            path=request.url.path,
            query_params=str(request.query_params) if request.query_params else None,
            client_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            trace_id=trace_id,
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
                trace_id=trace_id,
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
                trace_id=trace_id,
            )
            raise
