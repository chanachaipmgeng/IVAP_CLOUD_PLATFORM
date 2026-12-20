"""Model registry API — extends ai_model_versions (no live S3/MLflow)."""

from pathlib import Path
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.vision import AIModel, AIModelVersion
from app.services.model_registry_service import path_to_file_uri
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_register_list_get_activate(
    client: AsyncClient,
    company_admin_user: User,
    test_company,
    db_session: AsyncSession,
    tmp_path: Path,
):
    weight = tmp_path / "ppe_core.pt"
    weight.write_bytes(b"fake-weight-bytes-for-sha")
    headers = get_auth_headers(company_admin_user)

    r = await client.post(
        "/api/v1/model-registry",
        headers=headers,
        json={
            "name": "ppe_core",
            "version": "v1",
            "file_path": str(weight),
            "storage_uri": path_to_file_uri(str(weight)),
            "class_list": ["helmet", "vest"],
            "metrics": {"map50": 0.81, "map50_95": 0.55},
            "activate": True,
            "source": "test",
        },
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["name"] == "ppe_core"
    assert body["version"] == "v1"
    assert body["is_current"] is True
    assert body["sha256"] and len(body["sha256"]) == 64
    assert body["storage_uri"].startswith("file://")
    assert body["class_list"] == ["helmet", "vest"]
    assert body["metrics"]["map50"] == 0.81
    version_id = body["id"]

    listed = await client.get("/api/v1/model-registry", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1
    assert any(i["id"] == version_id for i in listed.json()["items"])

    got = await client.get(f"/api/v1/model-registry/{version_id}", headers=headers)
    assert got.status_code == 200
    assert got.json()["id"] == version_id

    # Second version, then activate it
    weight2 = tmp_path / "ppe_core_v2.pt"
    weight2.write_bytes(b"fake-weight-bytes-v2")
    r2 = await client.post(
        "/api/v1/model-registry",
        headers=headers,
        json={
            "name": "ppe_core",
            "version": "v2",
            "file_path": str(weight2),
            "activate": False,
        },
    )
    assert r2.status_code == 201
    v2 = r2.json()["id"]
    act = await client.post(f"/api/v1/model-registry/{v2}/activate", headers=headers)
    assert act.status_code == 200
    assert act.json()["is_current"] is True

    model = await db_session.get(AIModel, act.json()["ai_model_id"])
    assert model is not None
    await db_session.refresh(model)
    assert model.file_path == str(weight2)
    assert model.version == "v2"


@pytest.mark.asyncio
async def test_registry_requires_auth(client: AsyncClient):
    r = await client.get("/api/v1/model-registry")
    assert r.status_code in (401, 403)


@pytest.mark.asyncio
async def test_register_rejects_bad_uri(
    client: AsyncClient,
    company_admin_user: User,
):
    headers = get_auth_headers(company_admin_user)
    r = await client.post(
        "/api/v1/model-registry",
        headers=headers,
        json={
            "name": "x",
            "version": "1",
            "file_path": "/tmp/x.pt",
            "storage_uri": "http://example/x.pt",
        },
    )
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_get_missing_404(
    client: AsyncClient,
    company_admin_user: User,
):
    headers = get_auth_headers(company_admin_user)
    r = await client.get(f"/api/v1/model-registry/{uuid4()}", headers=headers)
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_cross_tenant_hidden(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
):
    """Versions belonging to another company must 404."""
    from app.models.tenant import Company

    other = Company(id=uuid4(), name="Other Co", slug=f"other-{uuid4().hex[:8]}")
    db_session.add(other)
    await db_session.flush()
    model = AIModel(
        id=uuid4(),
        company_id=other.id,
        name="OtherModel",
        model_type="yolov8",
        file_path="/app/models_store/other.pt",
        version="1",
        config={},
    )
    db_session.add(model)
    await db_session.flush()
    ver = AIModelVersion(
        ai_model_id=model.id,
        version_label="1",
        file_path="/app/models_store/other.pt",
        source="test",
        is_current=True,
        storage_uri="file:///app/models_store/other.pt",
    )
    db_session.add(ver)
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    r = await client.get(f"/api/v1/model-registry/{ver.id}", headers=headers)
    assert r.status_code == 404
