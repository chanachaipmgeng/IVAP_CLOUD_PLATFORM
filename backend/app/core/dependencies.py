from collections.abc import AsyncGenerator
from typing import Annotated
from uuid import UUID

import redis.asyncio as aioredis
from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.core.security import decode_access_token
from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.services import current_user_cache
from app.services.feature_flags import FeatureFlag, feature_flags


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_redis(request: Request) -> AsyncGenerator[aioredis.Redis, None]:
    """Yield the shared Redis pool from ``app.state`` (created in lifespan).
    Reuses the long-lived connection pool — no per-request overhead."""
    yield request.app.state.redis


async def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise UnauthorizedException()

    token = authorization.removeprefix("Bearer ")
    payload = decode_access_token(token)
    if payload is None:
        raise UnauthorizedException(detail="Invalid or expired token")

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
        return cached

    result = await db.execute(select(User).where(User.id == uid))
    user = result.scalar_one_or_none()
    if user is None:
        raise UnauthorizedException(detail="User not found")

    if not user.is_active:
        raise ForbiddenException(detail="User account is disabled")

    await current_user_cache.set_cached_user(redis, user)
    return user


async def require_ai_studio_enabled() -> None:
    """Router-level dependency: all ``/ai-studio`` routes return 403 when disabled."""
    if not feature_flags.is_enabled(FeatureFlag.ENABLE_AI_STUDIO):
        raise HTTPException(
            status_code=403,
            detail=f"Feature {FeatureFlag.ENABLE_AI_STUDIO.value} is disabled",
        )


def require_role(*allowed_roles: str):
    async def _role_checker(
        current_user: User = Depends(get_current_user),
    ) -> User:
        if current_user.role not in allowed_roles:
            raise ForbiddenException(
                detail=f"Role '{current_user.role}' is not allowed. "
                f"Required: {', '.join(allowed_roles)}"
            )
        return current_user

    return _role_checker


DBSession = Annotated[AsyncSession, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
RedisClient = Annotated[aioredis.Redis, Depends(get_redis)]
