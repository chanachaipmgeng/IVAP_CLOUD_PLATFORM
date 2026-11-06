"""The `app.core.exceptions` hierarchy is the only way the API signals HTTP
errors: every service raises an `AppException` subclass and the central
handler renders `{"detail": ...}` with the subclass's status code.

These tests pin the status codes/bodies of the subclasses that replaced the
last `fastapi.HTTPException` call-sites, and guard against that import coming
back under `backend/app`.
"""

from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import dependencies
from app.core.exceptions import (
    AppException,
    BadRequestException,
    ConflictException,
    ForbiddenException,
    GatewayTimeoutException,
    NotFoundException,
    ServiceUnavailableException,
    UnauthorizedException,
    register_exception_handlers,
)
from app.models.user import User
from app.services.feature_flags import FeatureFlag, feature_flags
from tests.conftest import get_auth_headers

APP_ROOT = Path(__file__).resolve().parents[1] / "app"


@pytest.mark.parametrize(
    ("exc_cls", "status"),
    [
        (BadRequestException, 400),
        (UnauthorizedException, 401),
        (ForbiddenException, 403),
        (NotFoundException, 404),
        (ConflictException, 409),
        (ServiceUnavailableException, 503),
        (GatewayTimeoutException, 504),
    ],
)
def test_subclass_status_codes(exc_cls: type[AppException], status: int) -> None:
    exc = exc_cls(detail="boom")
    assert isinstance(exc, AppException)
    assert exc.status_code == status
    assert exc.detail == "boom"


def test_new_subclasses_have_defaults() -> None:
    assert ServiceUnavailableException().detail
    assert GatewayTimeoutException().detail


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("exc_cls", "status"),
    [(ServiceUnavailableException, 503), (GatewayTimeoutException, 504)],
)
async def test_handler_renders_same_body_as_http_exception(
    exc_cls: type[AppException], status: int
) -> None:
    """The replaced `HTTPException(status_code=..., detail=...)` calls produced
    `{"detail": "..."}`; the AppException handler must emit the identical body."""
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/boom")
    async def _boom() -> None:
        raise exc_cls(detail="service detail text")

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://t") as c:
        r = await c.get("/boom")
    assert r.status_code == status
    assert r.json() == {"detail": "service detail text"}


@pytest.mark.asyncio
async def test_require_ai_studio_enabled_raises_forbidden(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        feature_flags,
        "is_enabled",
        lambda flag: flag is not FeatureFlag.ENABLE_AI_STUDIO,
    )
    with pytest.raises(ForbiddenException) as ei:
        await dependencies.require_ai_studio_enabled()
    assert ei.value.status_code == 403
    assert ei.value.detail == "Feature ENABLE_AI_STUDIO is disabled"


@pytest.mark.asyncio
async def test_require_flag_decorator_raises_forbidden(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(feature_flags, "is_enabled", lambda flag: False)

    @feature_flags.require_flag(FeatureFlag.ENABLE_WEBHOOK)
    async def guarded() -> str:
        return "ran"

    with pytest.raises(ForbiddenException) as ei:
        await guarded()
    assert ei.value.status_code == 403
    assert ei.value.detail == "Feature ENABLE_WEBHOOK is disabled"


@pytest.mark.asyncio
async def test_ai_studio_disabled_returns_403_over_http(
    client: AsyncClient,
    company_admin_user: User,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """End-to-end: the router-level AI Studio gate still yields 403 + detail."""
    monkeypatch.setattr(
        feature_flags,
        "is_enabled",
        lambda flag: flag is not FeatureFlag.ENABLE_AI_STUDIO,
    )
    r = await client.get(
        "/api/v1/ai-studio/datasets", headers=get_auth_headers(company_admin_user)
    )
    assert r.status_code == 403
    assert r.json() == {"detail": "Feature ENABLE_AI_STUDIO is disabled"}


@pytest.mark.asyncio
async def test_face_enroll_without_redis_returns_503(
    db_session: AsyncSession,
    company_admin_user: User,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`upload_face_embedding` raises ServiceUnavailableException (503) with the
    original detail when the queue path is forced and no Redis is available."""
    from app.services import user_service

    monkeypatch.setenv("FACE_ENROLL_ALWAYS_QUEUE", "1")
    with pytest.raises(ServiceUnavailableException) as ei:
        await user_service.upload_face_embedding(
            db_session,
            company_admin_user.id,
            b"not-an-image",
            company_admin_user,
            redis=None,
        )
    assert ei.value.status_code == 503
    assert ei.value.detail == "Redis is not available; cannot queue face enrollment."


@pytest.mark.asyncio
async def test_playground_timeout_returns_504(tmp_path: Path) -> None:
    """The playground wait loop raises GatewayTimeoutException (504) when the
    worker never writes a result."""
    from app.services import ai_studio_service

    class _NoResultRedis:
        async def get(self, _key: str) -> None:
            return None

    pending = tmp_path / "pending.jpg"
    pending.write_bytes(b"x")
    with pytest.raises(GatewayTimeoutException) as ei:
        await ai_studio_service._wait_playground_worker_result(
            _NoResultRedis(),  # type: ignore[arg-type]
            "job",
            str(pending),
            timeout_sec=0.01,
        )
    assert ei.value.status_code == 504
    assert "Playground inference timed out" in ei.value.detail
    # The pending upload is cleaned up on timeout, as before.
    assert not pending.exists()


def test_no_fastapi_http_exception_left_in_app() -> None:
    """Convention guard (see CLAUDE.md): services/endpoints raise
    `app.core.exceptions` classes, never `fastapi.HTTPException` directly."""
    offenders: list[str] = []
    for path in APP_ROOT.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if "HTTPException" in text:
            offenders.append(str(path.relative_to(APP_ROOT)))
    assert offenders == []
