"""Tenant company profile (logo + contact fields)."""

from __future__ import annotations

import os
import uuid as uuid_mod
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, ForbiddenException
from app.models.tenant import Company
from app.schemas.vision_schema import CompanyProfileResponse, CompanyProfileUpdate
from app.services.media_storage import (
    delete_stored_media,
    get_media_storage,
    resolve_media_url,
)
from app.services.superadmin_service import get_company

_LOGO_MAX_BYTES = 2 * 1024 * 1024
_ALLOWED_LOGO_EXT = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg")


def _unlink_logo_file(logo_url: str | None) -> None:
    delete_stored_media(logo_url)


def company_to_profile(company: Company) -> CompanyProfileResponse:
    data = CompanyProfileResponse.model_validate(company)
    return data.model_copy(update={"logo_url": resolve_media_url(data.logo_url)})


async def get_company_profile(
    db: AsyncSession, company_id: UUID
) -> CompanyProfileResponse:
    company = await get_company(db, company_id)
    return company_to_profile(company)


async def update_company_profile(
    db: AsyncSession,
    company_id: UUID,
    data: CompanyProfileUpdate,
) -> CompanyProfileResponse:
    company = await get_company(db, company_id)
    update_data = data.model_dump(exclude_unset=True)
    for key in ("contact_email", "contact_phone", "legal_name", "description"):
        if key in update_data and update_data[key] == "":
            update_data[key] = None
    if "contact_email" in update_data and update_data["contact_email"] is not None:
        update_data["contact_email"] = str(update_data["contact_email"])
    for field, value in update_data.items():
        setattr(company, field, value)
    await db.flush()
    await db.refresh(company)
    return company_to_profile(company)


async def upload_company_logo(
    db: AsyncSession,
    company_id: UUID,
    file_content: bytes,
    original_filename: str,
) -> CompanyProfileResponse:
    company = await get_company(db, company_id)
    ext = os.path.splitext(original_filename or "")[1].lower()
    if ext not in _ALLOWED_LOGO_EXT:
        raise BadRequestException(
            detail="Logo must be an image (jpg, png, webp, gif, svg)",
        )
    if len(file_content) > _LOGO_MAX_BYTES:
        raise BadRequestException(detail="Logo too large (max 2MB)")

    _unlink_logo_file(company.logo_url)

    fname = f"{company_id}_{uuid_mod.uuid4().hex[:10]}{ext or '.png'}"
    try:
        company.logo_url = get_media_storage().save(
            "company_logos", fname, file_content
        )
    except PermissionError as e:
        raise HTTPException(
            status_code=503,
            detail=(
                "Cannot write company logo files under company_logos. "
                "Rebuild the API image (entrypoint fixes volume permissions) or fix ownership of "
                "/app/company_logos for the API process."
            ),
        ) from e
    await db.flush()
    await db.refresh(company)
    return company_to_profile(company)


async def delete_company_logo(
    db: AsyncSession, company_id: UUID
) -> CompanyProfileResponse:
    company = await get_company(db, company_id)
    _unlink_logo_file(company.logo_url)
    company.logo_url = None
    await db.flush()
    await db.refresh(company)
    return company_to_profile(company)


def require_tenant_company_id(user_company_id: UUID | None) -> UUID:
    if user_company_id is None:
        raise ForbiddenException(detail="Company context required")
    return user_company_id
