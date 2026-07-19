"""Request-scoped DB session whose COMMIT happens *before* the response is sent.

Why: with the session owned by the ``get_db`` yield-dependency, the commit ran
in dependency teardown — *after* FastAPI already streamed the response to the
client. A client that fires a read immediately after a write (the SPA reloads
a list the instant a create returns 201) could hit the API before the commit
landed and read stale data. Proven live 2026-07-20: create location → 201 →
instant list GET → row missing (read-your-writes violation, ~ms window).

This middleware owns the session for HTTP requests instead:

    middleware: session = AsyncSessionLocal(); request.state.db = session
    get_db:     yields request.state.db (no commit)
    middleware: after call_next → commit (2xx/3xx) or rollback (4xx/5xx/raise),
                close — all BEFORE the response body leaves the server.

Exception handlers run inside ``call_next``, so handled errors surface here as
4xx/5xx responses → rollback, matching the old semantics. Sessions are lazy —
requests that never touch the DB (static mounts, health probes) cost nothing,
and ``in_transaction()`` guards the commit so no idle connection is opened.

WebSocket handlers (no HTTP middleware) keep the legacy commit-in-teardown
path inside ``get_db``.
"""

from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.db.session import AsyncSessionLocal


class DbSessionMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        session = AsyncSessionLocal()
        request.state.db = session
        try:
            response = await call_next(request)
            if session.in_transaction():
                if response.status_code < 400:
                    await session.commit()
                else:
                    await session.rollback()
            return response
        except Exception:
            if session.in_transaction():
                await session.rollback()
            raise
        finally:
            await session.close()
