from __future__ import annotations

from collections.abc import AsyncGenerator, Awaitable, Callable
from typing import TYPE_CHECKING, Annotated, Any
from uuid import UUID

import redis.asyncio as aioredis
from fastapi import Depends, Header, Request
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.requests import HTTPConnection

from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.core.security import decode_access_token
from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.services import current_user_cache
from app.services.feature_flags import FeatureFlag, feature_flags

# redis 4.x Redis is not a runtime generic; stubs still want a type arg under
# disallow_any_generics. Keep the subscript for mypy only.
if TYPE_CHECKING:
    RedisT = aioredis.Redis[Any]
else:
    RedisT = aioredis.Redis


async def get_db(conn: HTTPConnection) -> AsyncGenerator[AsyncSession, None]:
    # HTTP requests: the session is owned by DbSessionMiddleware, which commits
    # BEFORE the response is sent (read-your-writes; see middlewares/db_session.py).
    existing = getattr(conn.state, "db", None)
    if existing is not None:
        yield existing
        return

    # WebSockets / non-middleware contexts: legacy commit-in-teardown path.
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_redis(request: Request) -> AsyncGenerator[RedisT, None]:
    """Yield the shared Redis pool from ``app.state`` (created in lifespan).
    Reuses the long-lived connection pool — no per-request overhead."""
    yield request.app.state.redis


async def _apply_tenant_context(db: AsyncSession, user: User) -> None:
    """Defense-in-depth: pin this request's transaction to the caller's tenant.

    Postgres RLS policies (migration 042) then constrain every query in the
    request — even one that forgot its ``company_id`` filter — to the JWT's
    company. Transaction-local (``set_config(..., true)``), so the pooled
    connection is clean for the next request. No-op for platform superadmins
    (no tenant scope) and off Postgres (unit tests run on SQLite)."""
    if user.company_id is None:
        return
    try:
        if db.get_bind().dialect.name != "postgresql":
            return
    except Exception:
        return
    await db.execute(
        text("SELECT set_config('app.current_company_id', :cid, true)"),
        {"cid": str(user.company_id)},
    )


#: Paths a token stamped ``mfa_pending`` may still reach — everything needed to
#: read who you are, enroll TOTP, and get out again. Suffix match against the
#: request path so the ``/api/v1`` prefix (and any root_path) is irrelevant.
_MFA_ENROLLMENT_ALLOWED_SUFFIXES: tuple[str, ...] = (
    "/auth/me",
    "/auth/logout",
    "/auth/refresh",
    "/auth/mfa/setup",
    "/auth/mfa/enable",
    "/auth/session-policy",
    "/system/features",
)


def _enforce_mfa_enrollment(
    payload: dict[str, Any], conn: HTTPConnection | None
) -> None:
    """Reject non-enrollment traffic from a token that owes a TOTP enrollment.

    The claim is stamped at token issue (see ``user_service.issue_auth_tokens``),
    so this costs no query. ``/auth/refresh`` stays open on purpose: it is how a
    freshly enrolled user trades the restricted token for a full one.
    """
    if not payload.get("mfa_pending"):
        return
    path = getattr(getattr(conn, "url", None), "path", "") or ""
    if any(path.endswith(suffix) for suffix in _MFA_ENROLLMENT_ALLOWED_SUFFIXES):
        return
    raise ForbiddenException(detail="MFA_ENROLLMENT_REQUIRED")


async def get_current_user(
    conn: HTTPConnection,
    authorization: Annotated[str | None, Header()] = None,
    db: AsyncSession = Depends(get_db),
    redis: RedisT = Depends(get_redis),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise UnauthorizedException()

    token = authorization.removeprefix("Bearer ")
    payload = decode_access_token(token)
    if payload is None:
        raise UnauthorizedException(detail="Invalid or expired token")

    _enforce_mfa_enrollment(payload, conn)

    from app.services import token_revocation_service

    if await token_revocation_service.is_token_revoked(redis, payload):
        raise UnauthorizedException(detail="Token has been revoked")

    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedException(detail="Invalid token payload")

    try:
        uid = UUID(str(user_id))
    except (ValueError, TypeError):
        raise UnauthorizedException(detail="Invalid token payload") from None

    cached = await current_user_cache.get_cached_user(redis, uid)
    if cached is not None:
        if not cached.is_active:
            raise ForbiddenException(detail="User account is disabled")
        await _apply_tenant_context(db, cached)
        return cached

    result = await db.execute(select(User).where(User.id == uid))
    user = result.scalar_one_or_none()
    if user is None:
        raise UnauthorizedException(detail="User not found")

    if not user.is_active:
        raise ForbiddenException(detail="User account is disabled")

    await current_user_cache.set_cached_user(redis, user)
    await _apply_tenant_context(db, user)
    return user


async def get_current_user_optional(
    conn: HTTPConnection,
    authorization: Annotated[str | None, Header()] = None,
    db: AsyncSession = Depends(get_db),
    redis: RedisT = Depends(get_redis),
) -> User | None:
    """Like :func:`get_current_user` but returns ``None`` instead of raising
    when no/invalid credentials are supplied.

    Lets an endpoint stay publicly accessible while still tailoring its
    response for an authenticated caller (e.g. ``/system/features`` merging the
    caller's tenant ``feature_overrides``)."""
    if not authorization or not authorization.startswith("Bearer "):
        return None
    try:
        return await get_current_user(
            conn, authorization=authorization, db=db, redis=redis
        )
    except (UnauthorizedException, ForbiddenException):
        return None


async def require_ai_studio_enabled() -> None:
    """Router-level dependency: all ``/ai-studio`` routes return 403 when disabled."""
    if not feature_flags.is_enabled(FeatureFlag.ENABLE_AI_STUDIO):
        raise ForbiddenException(
            detail=f"Feature {FeatureFlag.ENABLE_AI_STUDIO.value} is disabled"
        )


def require_role(*allowed_roles: str) -> Callable[..., Awaitable[User]]:
    async def _role_checker(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        from app.services import rbac_service

        if not await rbac_service.user_has_any_role(db, current_user, *allowed_roles):
            effective = await rbac_service.get_effective_role_codes(db, current_user)
            shown = ", ".join(sorted(effective)) or current_user.role
            raise ForbiddenException(
                detail=f"Role '{shown}' is not allowed. "
                f"Required: {', '.join(allowed_roles)}"
            )
        return current_user

    return _role_checker


def require_permission(*permissions: str) -> Callable[..., Awaitable[User]]:
    """Permission-based guard (maps to ``role_permissions`` rows)."""

    async def _perm_checker(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        from app.services import rbac_service

        if not await rbac_service.user_has_any_permission(
            db, current_user, *permissions
        ):
            raise ForbiddenException(
                detail=f"Missing permission. Required one of: {', '.join(permissions)}"
            )
        return current_user

    return _perm_checker


DBSession = Annotated[AsyncSession, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
RedisClient = Annotated[RedisT, Depends(get_redis)]


# ──────────────────────────────────────────────────────────────────────────────
# Tenant company-ID resolution helpers (shared across all endpoint modules)
# ──────────────────────────────────────────────────────────────────────────────
from app.models.user import User  # noqa: E402 – keep grouped with type alias block


def resolve_tenant_company_id(
    user: User, company_id: UUID | None = None
) -> UUID | None:
    """Return the effective company ID for a request.

    * **Superadmin** → ``company_id`` as-is (may be ``None``).
    * **Other roles** → ``user.company_id`` (ignores the query param).

    Use this when the endpoint can work without a company filter
    (e.g. dashboard, events, locations).
    """
    from app.services import rbac_service

    if rbac_service.is_platform_superadmin(user):
        return company_id
    return user.company_id


def resolve_tenant_company_id_strict(
    user: User, company_id: UUID | None = None
) -> UUID:
    """Like :func:`resolve_tenant_company_id` but **raises** when the result
    would be ``None`` — use for endpoints that always need a company context
    (e.g. cameras, pipelines).
    """
    from app.core.exceptions import (
        BadRequestException,  # avoid circular at module level
    )

    cid = resolve_tenant_company_id(user, company_id)
    if cid is None:
        raise BadRequestException(detail="company_id is required")
    return cid
