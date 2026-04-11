"""
API Key service – generate, validate and revoke tenant-scoped API keys.

Keys use an ``aiv_`` prefix, are stored as SHA-256 hashes, and validated via
the first 10 characters (prefix) for quick DB lookups.
"""

import hashlib
import secrets
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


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
        scopes: Optional[list[str]] = None,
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
        await self.db.commit()
        await self.db.refresh(row)
        return row, raw

    async def validate(self, raw_key: str):
        """Validate a key and bump *last_used_at*. Returns the row or ``None``."""
        if not raw_key.startswith("aiv_"):
            return None

        from app.models.api_key import ApiKey

        key_hash = self._hash(raw_key)
        result = await self.db.execute(
            select(ApiKey).where(ApiKey.key_hash == key_hash)
        )
        row = result.scalar_one_or_none()
        if not row or not row.is_active:
            return None
        if row.expires_at and row.expires_at < datetime.now(timezone.utc):
            return None

        row.last_used_at = datetime.now(timezone.utc)
        await self.db.commit()
        return row

    async def revoke(self, key_id: UUID, company_id: UUID):
        from app.models.api_key import ApiKey

        row = await self.db.get(ApiKey, key_id)
        if not row or row.company_id != company_id:
            raise ValueError("API Key not found")
        row.is_active = False
        row.revoked_at = datetime.now(timezone.utc)
        await self.db.commit()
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
