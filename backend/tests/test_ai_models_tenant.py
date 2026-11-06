from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.vision import AIModel
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_tenant_ai_model_versions_and_update(
    client: AsyncClient,
    company_admin_user: User,
    test_company,
    db_session: AsyncSession,
):
    m = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="TenantModel",
        model_type="yolov8",
        file_path="/app/models_store/t_a.pt",
        version="1",
        config={},
    )
    db_session.add(m)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    mid = str(m.id)

    v0 = await client.get(f"/api/v1/ai-models/{mid}/versions", headers=headers)
    assert v0.status_code == 200
    assert v0.json()["previous_file_paths"] == []

    r_put = await client.put(
        f"/api/v1/ai-models/{mid}",
        headers=headers,
        json={"file_path": "/app/models_store/t_b.pt"},
    )
    assert r_put.status_code == 200

    v1 = await client.get(f"/api/v1/ai-models/{mid}/versions", headers=headers)
    assert v1.status_code == 200
    j = v1.json()
    assert j["current_file_path"] == "/app/models_store/t_b.pt"
    assert j["previous_file_paths"] == ["/app/models_store/t_a.pt"]


@pytest.mark.asyncio
async def test_dashboard_aggregates_respects_heatmap_timezone_param(
    client: AsyncClient,
    company_admin_user: User,
):
    headers = get_auth_headers(company_admin_user)
    r = await client.get(
        "/api/v1/dashboard/aggregates",
        headers=headers,
        params={"heatmap_timezone": "Asia/Bangkok", "days": 7},
    )
    assert r.status_code == 200
    body = r.json()
    assert body.get("events_heatmap_timezone") == "Asia/Bangkok"
    assert isinstance(body.get("events_by_dow_hour"), list)


@pytest.mark.asyncio
async def test_dashboard_aggregates_invalid_timezone_falls_back_utc(
    client: AsyncClient,
    company_admin_user: User,
):
    headers = get_auth_headers(company_admin_user)
    r = await client.get(
        "/api/v1/dashboard/aggregates",
        headers=headers,
        params={"heatmap_timezone": "Not/A/Real!!!Zone", "days": 7},
    )
    assert r.status_code == 200
    assert r.json().get("events_heatmap_timezone") == "UTC"
