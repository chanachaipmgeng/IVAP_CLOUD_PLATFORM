"""PUT /settings/retention — per-tenant data retention policy (kanban 4.4 backend)."""

import pytest
from httpx import AsyncClient

from app.models.user import User
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_set_and_merge_retention_policy(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)

    r1 = await client.put(
        "/api/v1/settings/retention",
        headers=headers,
        json={"events_days": 14, "snapshots_days": 7},
    )
    assert r1.status_code == 200
    pol = r1.json()["retention_policy"]
    assert pol["events_days"] == 14 and pol["snapshots_days"] == 7

    # Partial update merges (existing keys preserved).
    r2 = await client.put(
        "/api/v1/settings/retention",
        headers=headers,
        json={"clips_days": 30},
    )
    assert r2.status_code == 200
    pol = r2.json()["retention_policy"]
    assert pol["clips_days"] == 30
    assert pol["events_days"] == 14  # preserved
    assert pol["snapshots_days"] == 7


@pytest.mark.asyncio
async def test_retention_rejects_negative(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    r = await client.put(
        "/api/v1/settings/retention", headers=headers, json={"events_days": -1}
    )
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_retention_requires_auth(client: AsyncClient):
    r = await client.put("/api/v1/settings/retention", json={"events_days": 7})
    assert r.status_code == 401
