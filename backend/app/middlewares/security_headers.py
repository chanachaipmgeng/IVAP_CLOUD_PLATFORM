"""
Security-headers middleware – hardens every response with OWASP-recommended
HTTP security headers.  Swagger/ReDoc endpoints get a relaxed CSP so the UI
still loads properly.
"""

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

_SWAGGER_PATHS = {"/docs", "/redoc", "/openapi.json"}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp):
        super().__init__(app)
        self._headers = {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "X-XSS-Protection": "1; mode=block",
            "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            # Applies to API responses (JSON + mounted static files); the Angular
            # app is served by its own nginx with its own CSP. No inline/eval
            # scripts are needed here, so keep script-src locked to 'self'.
            "Content-Security-Policy": (
                "default-src 'self'; "
                "script-src 'self'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: https:; "
                "font-src 'self' data:; "
                "connect-src 'self' https: ws: wss:; "
                "frame-ancestors 'none';"
            ),
            "Permissions-Policy": (
                "geolocation=(), microphone=(), camera=(), "
                "payment=(), usb=()"
            ),
        }
        self._swagger_csp = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "img-src 'self' data: https:; "
            "font-src 'self' data: https://cdn.jsdelivr.net; "
            "connect-src 'self' https: http://localhost:* http://127.0.0.1:* "
            "ws://localhost:* ws://127.0.0.1:*;"
        )

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)

        if request.url.path in _SWAGGER_PATHS:
            for header, value in self._headers.items():
                if header != "Content-Security-Policy":
                    response.headers[header] = value
            response.headers["Content-Security-Policy"] = self._swagger_csp
        else:
            for header, value in self._headers.items():
                response.headers[header] = value

        return response
