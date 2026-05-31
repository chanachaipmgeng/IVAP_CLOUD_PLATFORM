"""Encrypted stream credentials per camera."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException
from app.models.stream_credential import StreamCredential
from app.models.vision import Camera
from app.utils.credential_crypto import decrypt_credentials, encrypt_credentials


def _username_hint(username: str | None) -> str | None:
    if not username or not username.strip():
        return None
    u = username.strip()
    if len(u) <= 4:
        return u
    return f"{u[:2]}…{u[-1]}"


async def upsert_stream_credentials(
    db: AsyncSession,
    camera: Camera,
    *,
    username: str | None = None,
    password: str | None = None,
) -> StreamCredential:
    if not password and not username:
        raise ValueError("username or password required")

    blob = encrypt_credentials(
        {"username": username or "", "password": password or ""},
    )
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(StreamCredential).where(StreamCredential.camera_id == camera.id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        row = StreamCredential(
            id=uuid4(),
            camera_id=camera.id,
            company_id=camera.company_id,
            credential_blob=blob,
            username_hint=_username_hint(username),
            rotated_at=now,
        )
        db.add(row)
    else:
        row.credential_blob = blob
        row.username_hint = _username_hint(username)
        row.rotated_at = now
    await db.flush()
    return row


async def delete_stream_credentials(
    db: AsyncSession,
    camera_id: UUID,
    company_id: UUID,
) -> None:
    result = await db.execute(
        select(StreamCredential).where(
            StreamCredential.camera_id == camera_id,
            StreamCredential.company_id == company_id,
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise NotFoundException(detail="Stream credentials not found")
    await db.delete(row)
    await db.flush()


async def get_decrypted_credentials(
    db: AsyncSession,
    camera_id: UUID,
    company_id: UUID,
) -> dict[str, str] | None:
    result = await db.execute(
        select(StreamCredential).where(
            StreamCredential.camera_id == camera_id,
            StreamCredential.company_id == company_id,
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        return None
    data = decrypt_credentials(row.credential_blob)
    return {
        "username": str(data.get("username") or ""),
        "password": str(data.get("password") or ""),
    }


async def get_credential_status(
    db: AsyncSession,
    camera_id: UUID,
    company_id: UUID,
) -> dict[str, object]:
    result = await db.execute(
        select(StreamCredential).where(
            StreamCredential.camera_id == camera_id,
            StreamCredential.company_id == company_id,
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        return {"configured": False}
    return {
        "configured": True,
        "username_hint": row.username_hint,
        "rotated_at": row.rotated_at,
    }
