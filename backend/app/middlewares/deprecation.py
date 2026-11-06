"""Emit RFC 8594 Deprecation / Sunset headers for deprecated FastAPI routes.

Routes marked ``deprecated=True`` (see ``docs/api-versioning.md`` and dashboard
legacy aggregates) receive response headers so clients and API gateways can
detect the sunset window without reading OpenAPI.
"""

from __future__ import annotations

from fastapi import Request
from fastapi.routing import APIRoute
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.utils.api_versioning import (
    DEPRECATION_HEADER,
    SUNSET_HEADER,
    get_deprecation_headers,
    get_version_from_path,
)

# Default sunset for route-level deprecations when none is configured on the version.
_DEFAULT_ROUTE_SUNSET = "Sat, 01 Jul 2027 00:00:00 GMT"


class DeprecationHeadersMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp, default_sunset: str = _DEFAULT_ROUTE_SUNSET):
        super().__init__(app)
        self.default_sunset = default_sunset

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)

        version = get_version_from_path(request.url.path)
        if version:
            for key, value in get_deprecation_headers(version).items():
                response.headers.setdefault(key, value)

        route = request.scope.get("route")
        if isinstance(route, APIRoute) and route.deprecated:
            # RFC 8594
            response.headers.setdefault("Deprecation", "true")
            response.headers.setdefault("Sunset", self.default_sunset)
            # Project aliases (also used by version-level helpers)
            response.headers.setdefault(DEPRECATION_HEADER, "true")
            response.headers.setdefault(SUNSET_HEADER, self.default_sunset)

        return response
