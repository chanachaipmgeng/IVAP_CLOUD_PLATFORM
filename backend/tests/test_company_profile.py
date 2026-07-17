"""Company profile + logo upload (tenant Settings)."""

import builtins
import io

import pytest
from httpx import AsyncClient

from app.models.user import User
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_get_company_profile(
    client: AsyncClient,
    company_admin_user: User,
):
    headers = get_auth_headers(company_admin_user)
    response = await client.get("/api/v1/settings/company", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["name"]
    assert body["slug"]
    assert body.get("locale") in ("th", "en", None) or "locale" in body


@pytest.mark.asyncio
async def test_update_company_profile(
    client: AsyncClient,
    company_admin_user: User,
):
    headers = get_auth_headers(company_admin_user)
    response = await client.put(
        "/api/v1/settings/company",
        headers=headers,
        json={
            "legal_name": "Acme Manufacturing Co., Ltd.",
            "contact_email": "security@acmemfg.com",
            "contact_phone": "+6620000000",
            "locale": "en",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["legal_name"] == "Acme Manufacturing Co., Ltd."
    assert body["contact_email"] == "security@acmemfg.com"
    assert body["locale"] == "en"


@pytest.mark.asyncio
async def test_upload_and_delete_company_logo(
    client: AsyncClient,
    company_admin_user: User,
):
    headers = get_auth_headers(company_admin_user)
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
        b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    files = {"file": ("logo.png", io.BytesIO(png), "image/png")}
    up = await client.post(
        "/api/v1/settings/company/logo",
        headers=headers,
        files=files,
    )
    assert up.status_code == 200
    logo_url = up.json().get("logo_url")
    assert logo_url and logo_url.startswith("/company-logos/")

    rm = await client.delete("/api/v1/settings/company/logo", headers=headers)
    assert rm.status_code == 200
    assert rm.json().get("logo_url") is None


@pytest.mark.asyncio
async def test_upload_company_logo_write_permission_denied(
    client: AsyncClient,
    company_admin_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    """Unwritable logo dir returns 503 with actionable detail (not opaque 500)."""
    real_open = builtins.open

    def guarded_open(path, mode="r", *args, **kwargs):
        if "w" in mode:
            raise PermissionError("EACCES")
        return real_open(path, mode, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", guarded_open)

    headers = get_auth_headers(company_admin_user)
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
        b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    files = {"file": ("logo.png", io.BytesIO(png), "image/png")}
    response = await client.post(
        "/api/v1/settings/company/logo",
        headers=headers,
        files=files,
    )
    assert response.status_code == 503
    detail = response.json().get("detail", "")
    assert "company_logos" in detail


@pytest.mark.asyncio
async def test_company_profile_requires_tenant(
    client: AsyncClient,
    superadmin_user: User,
):
    headers = get_auth_headers(superadmin_user)
    response = await client.get("/api/v1/settings/company", headers=headers)
    assert response.status_code == 403
