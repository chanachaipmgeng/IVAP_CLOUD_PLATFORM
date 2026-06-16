"""GET /system/features — per-tenant feature_overrides wiring (kanban 4.3).

The endpoint stays public/tenant-agnostic for anonymous callers, but merges the
authenticated caller's ``Company.feature_overrides`` (whitelisted boolean keys
only) on top of the environment-derived defaults.
"""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.system_features import OVERRIDABLE_FEATURE_KEYS
from app.models.tenant import Company
from app.models.user import User
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_anonymous_gets_platform_defaults(client: AsyncClient):
    r = await client.get("/api/v1/system/features")
    assert r.status_code == 200
    # Shape is intact and the endpoint is reachable without auth.
    assert "sso_login" in r.json()
    assert "client_bbox_overlay" in r.json()


@pytest.mark.asyncio
async def test_authenticated_overrides_applied(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    company_admin_user: User,
):
    # Baseline (anonymous) values to flip against, so assertions hold for any env.
    base = (await client.get("/api/v1/system/features")).json()

    test_company.feature_overrides = {
        "sso_login": not base["sso_login"],
        "client_bbox_overlay": not base["client_bbox_overlay"],
    }
    db_session.add(test_company)
    await db_session.commit()

    r = await client.get(
        "/api/v1/system/features", headers=get_auth_headers(company_admin_user)
    )
    assert r.status_code == 200
    body = r.json()
    assert body["sso_login"] == (not base["sso_login"])
    assert body["client_bbox_overlay"] == (not base["client_bbox_overlay"])


@pytest.mark.asyncio
async def test_non_whitelisted_and_non_bool_overrides_ignored(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    company_admin_user: User,
):
    base = (await client.get("/api/v1/system/features")).json()
    assert "kafka_broker" not in OVERRIDABLE_FEATURE_KEYS

    test_company.feature_overrides = {
        "kafka_broker": not base["kafka_broker"],  # not whitelisted → ignored
        "sso_login": "true",  # non-bool → ignored
        "totally_unknown": True,  # unknown key → ignored, never injected
    }
    db_session.add(test_company)
    await db_session.commit()

    body = (
        await client.get(
            "/api/v1/system/features", headers=get_auth_headers(company_admin_user)
        )
    ).json()
    assert body["kafka_broker"] == base["kafka_broker"]
    assert body["sso_login"] == base["sso_login"]
    assert "totally_unknown" not in body
