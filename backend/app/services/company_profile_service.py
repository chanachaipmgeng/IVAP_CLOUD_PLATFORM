"""Tenant company profile (logo + contact fields)."""

from __future__ import annotations

import os
import uuid as uuid_mod
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from fastapi import HTTPException

from app.core.exceptions import BadRequestException, ForbiddenException
from app.models.tenant import Company
from app.schemas.vision_schema import CompanyProfileResponse, CompanyProfileUpdate
from app.services.superadmin_service import get_company
from app.utils.runtime_paths import resolve_writable_dir

_LOGO_MAX_BYTES = 2 * 1024 * 1024
_ALLOWED_LOGO_EXT = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg")


def _logo_dir() -> str:
    return resolve_writable_dir("COMPANY_LOGO_DIR")


def _unlink_logo_file(logo_url: str | None) -> None:
    if not logo_url or not logo_url.startswith("/company-logos/"):
        return
    fname = logo_url.rsplit("/", 1)[-1]
    if not fname or ".." in fname:
        return
    path = os.path.join(_logo_dir(), fname)
    try:
        if os.path.isfile(path):
            os.remove(path)
    except OSError:
        pass


def company_to_profile(company: Company) -> CompanyProfileResponse:
    return CompanyProfileResponse.model_validate(company)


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

    logo_dir = _logo_dir()
    os.makedirs(logo_dir, exist_ok=True)
    fname = f"{company_id}_{uuid_mod.uuid4().hex[:10]}{ext or '.png'}"
    fpath = os.path.join(logo_dir, fname)
    try:
        with open(fpath, "wb") as f:
            f.write(file_content)
    except PermissionError as e:
        raise HTTPException(
            status_code=503,
            detail=(
                "Cannot write company logo files under company_logos. "
                "Rebuild the API image (entrypoint fixes volume permissions) or fix ownership of "
                "/app/company_logos for the API process."
            ),
        ) from e

    company.logo_url = f"/company-logos/{fname}"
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
