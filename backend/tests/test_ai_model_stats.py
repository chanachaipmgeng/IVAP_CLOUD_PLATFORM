import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import uuid4

from app.models.user import User
from app.models.vision import AIModel, Camera, Pipeline
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_ai_model_stats_empty(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="StatsModel",
        model_type="yolov8",
        file_path="/tmp/stats.pt",
        version="1",
        config=None,
    )
    db_session.add(mdl)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    r = await client.get(f"/api/v1/ai-models/{mdl.id}/stats?days=7", headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert data["total_events"] == 0
    assert data["avg_confidence"] is None
    assert data["events_by_day"] == []
    assert data["top_event_types"] == []
