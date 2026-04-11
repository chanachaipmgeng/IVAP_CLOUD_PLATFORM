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
        response.headers["X-Powered-By"] = "FastAPI"
        return response
