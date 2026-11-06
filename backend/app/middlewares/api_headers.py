"""
API-headers middleware – adds standard governance headers to every response.
"""

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware


class APIHeadersMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app,
        api_version: str = "1.0.0",
        server_name: str = "ai-vision-platform",
    ):
        super().__init__(app)
        self.api_version = api_version
        self.server_name = server_name

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-API-Version"] = self.api_version
        response.headers["X-API-Server"] = self.server_name
        # Authenticated JSON API responses must never be cached: without this,
        # browsers may apply heuristic caching and serve a stale list right
        # after a mutation (seen live 2026-07-20: create → 201 → instant list
        # reload answered from browser cache without the new row). Media
        # mounts (/snapshots, /clips, …) are intentionally exempt — they use
        # immutable, uuid-named files cached by nginx and the browser.
        if (
            request.url.path.startswith("/api/")
            and "cache-control" not in response.headers
        ):
            response.headers["Cache-Control"] = "no-store"
        return response
