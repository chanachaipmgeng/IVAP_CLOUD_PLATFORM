import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Any
import json
import os

from app.models.vision import Camera, AIModel
from app.services.tenant_provision_service import provision_starter_models
from app.models.tenant import Company
from app.core.platform_models import PLATFORM_MODEL_CATALOG
from tests.conftest import get_auth_headers

pytestmark = pytest.mark.asyncio

async def test_list_presets(client: AsyncClient, superadmin_user):
    headers = get_auth_headers(superadmin_user)
    res = await client.get(
        "/api/v1/pipelines/presets",
        headers=headers
    )
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    # We should have at least the th_ppe_core preset
    codes = [p["preset_code"] for p in data]
    assert "th_ppe_core" in codes

async def test_create_pipeline_from_preset(
    client: AsyncClient,
    superadmin_user,
    db_session: AsyncSession,
    test_company: Company
):
    headers = get_auth_headers(superadmin_user)
    
    # Ensure models are provisioned
    await provision_starter_models(db_session, test_company.id)

    # Create a camera
    camera = Camera(
        company_id=test_company.id,
        name="Test Camera",
        stream_url="rtsp://localhost/test",
        protocol="rtsp",
        is_active=True
    )
    db_session.add(camera)
    await db_session.commit()
    await db_session.refresh(camera)

    payload = {
        "preset_code": "th_ppe_core",
        "camera_id": str(camera.id),
        "name": "Factory Entrance PPE"
    }

    res = await client.post(
        f"/api/v1/pipelines/from-preset?company_id={test_company.id}",
        json=payload,
        headers=headers
    )
    assert res.status_code == 201, res.text
    data = res.json()
    assert data["name"] == "Factory Entrance PPE"
    assert data["camera_id"] == str(camera.id)
    assert "ai_config" in data
    assert data["ai_config"]["cascade"]["enabled"] is True
    
    models_config = data["ai_config"]["cascade"]["models"]
    assert len(models_config) == 2
    roles = [m["role"] for m in models_config]
    assert "person_detection" in roles
    assert "attribute_detection" in roles
