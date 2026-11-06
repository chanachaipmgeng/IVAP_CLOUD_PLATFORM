"""DeprecationHeadersMiddleware emits RFC 8594 headers on deprecated routes."""

import pytest
from httpx import AsyncClient

from app.models.user import User
from app.utils import api_versioning as versioning
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_deprecated_dashboard_routes_set_headers(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    resp = await client.get("/api/v1/dashboard/summary", headers=headers)
    assert resp.status_code == 200
    assert resp.headers.get("Deprecation") == "true"
    assert resp.headers.get("Sunset")
    assert resp.headers.get("X-API-Deprecation") == "true"


@pytest.mark.asyncio
async def test_current_routes_omit_deprecation_header(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    resp = await client.get("/api/v1/dashboard/aggregates", headers=headers)
    assert resp.status_code == 200
    assert resp.headers.get("Deprecation") is None


@pytest.mark.asyncio
async def test_version_level_deprecation_headers(
    client: AsyncClient, company_admin_user: User, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setitem(
        versioning.API_VERSIONS,
        "v1",
        {
            "status": versioning.VersionStatus.DEPRECATED,
            "released_at": "2025-01-01",
            "deprecated_at": "2026-11-01",
            "sunset_date": "2027-08-01",
            "support_until": "2027-12-31",
        },
    )
    headers = get_auth_headers(company_admin_user)
    resp = await client.get("/api/v1/dashboard/aggregates", headers=headers)
    assert resp.status_code == 200
    assert "true" in (resp.headers.get("Deprecation") or "")
    assert resp.headers.get("Sunset") == "2027-08-01"
