"""
API Key service – generate, validate, rotate and revoke tenant-scoped API keys.

Keys use an ``aiv_`` prefix, are stored as SHA-256 hashes, and validated via
the first 10 characters (prefix) for quick DB lookups. Rotation keeps the
previous hash valid until ``grace_until``.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings


class ApiKeyService:
    def __init__(self, db: AsyncSession):
        self.db = db

    @staticmethod
    def _hash(key: str) -> str:
        return hashlib.sha256(key.encode()).hexdigest()

    async def create(
        self,
        company_id: UUID,
        created_by: UUID,
        name: str,
        scopes: list[str] | None = None,
    ):
        """
        Create a new API key.  Returns ``(db_row, raw_key)`` – the raw key
        is shown **only once**.
        """
        from app.models.api_key import ApiKey  # deferred to avoid circular imports

        raw = f"aiv_{secrets.token_urlsafe(32)}"
        row = ApiKey(
            company_id=company_id,
            created_by=created_by,
            name=name,
            key_hash=self._hash(raw),
            prefix=raw[:10],
            scopes=scopes or [],
        )
        self.db.add(row)
        await self.db.flush()
        await self.db.refresh(row)
        return row, raw

    async def validate(self, raw_key: str):
        """Validate a key and bump *last_used_at*. Returns the row or ``None``."""
        if not raw_key.startswith("aiv_"):
            return None

        from app.models.api_key import ApiKey

        key_hash = self._hash(raw_key)
        now = datetime.now(UTC)
        result = await self.db.execute(
            select(ApiKey).where(
                or_(
                    ApiKey.key_hash == key_hash,
                    ApiKey.previous_key_hash == key_hash,
                )
            )
        )
        row = result.scalar_one_or_none()
        if not row or not row.is_active:
            return None

        def _aware(dt: datetime | None) -> datetime | None:
            if dt is None:
                return None
            if dt.tzinfo is None:
                return dt.replace(tzinfo=UTC)
            return dt

        expires_at = _aware(row.expires_at)
        grace_until = _aware(row.grace_until)
        if expires_at and expires_at < now:
            return None

        # Previous secret only accepted while grace window is open.
        if row.key_hash != key_hash:
            if grace_until is None or grace_until < now:
                return None

        # Lazily clear expired previous secret.
        if row.previous_key_hash and grace_until is not None and grace_until < now:
            row.previous_key_hash = None
            row.previous_prefix = None
            row.grace_until = None

        row.last_used_at = now
        await self.db.flush()
        return row

    async def rotate(
        self,
        key_id: UUID,
        company_id: UUID,
        *,
        grace_seconds: int | None = None,
    ):
        """Issue a new secret; keep the old one valid until grace expires.

        Returns ``(db_row, raw_key)``.
        """
        from app.models.api_key import ApiKey

        row = await self.db.get(ApiKey, key_id)
        if not row or row.company_id != company_id or not row.is_active:
            raise ValueError("API Key not found")

        settings = get_settings()
        grace = (
            grace_seconds
            if grace_seconds is not None
            else int(settings.API_KEY_ROTATION_GRACE_SECONDS)
        )
        raw = f"aiv_{secrets.token_urlsafe(32)}"
        row.previous_key_hash = row.key_hash
        row.previous_prefix = row.prefix
        row.key_hash = self._hash(raw)
        row.prefix = raw[:10]
        row.grace_until = datetime.now(UTC) + timedelta(seconds=max(grace, 0))
        await self.db.flush()
        await self.db.refresh(row)
        return row, raw

    async def revoke(self, key_id: UUID, company_id: UUID):
        from app.models.api_key import ApiKey

        row = await self.db.get(ApiKey, key_id)
        if not row or row.company_id != company_id:
            raise ValueError("API Key not found")
        row.is_active = False
        row.revoked_at = datetime.now(UTC)
        row.previous_key_hash = None
        row.previous_prefix = None
        row.grace_until = None
        await self.db.flush()
        return row

    async def list_keys(self, company_id: UUID):
        from app.models.api_key import ApiKey

        result = await self.db.execute(
            select(ApiKey).where(
                ApiKey.company_id == company_id,
                ApiKey.is_active == True,  # noqa: E712
            )
        )
        return result.scalars().all()
