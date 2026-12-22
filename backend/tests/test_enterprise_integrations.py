"""Enterprise data integration API — CRUD, flag gate, RBAC, retry."""

from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event
from app.models.integration import IntegrationDelivery, IntegrationEndpoint
from app.models.user import User
from app.models.vision import AIModel, Camera, Pipeline
from app.services import rbac_service
from tests.conftest import get_auth_headers


def test_integrations_permissions_in_catalog():
    catalog = set(rbac_service.KNOWN_PERMISSIONS)
    assert "integrations:read" in catalog
    assert "integrations:write" in catalog
    assert "integrations:deliveries:read" in catalog


@pytest.mark.asyncio
async def test_create_integration_rejects_private_url(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    await rbac_service.ensure_system_roles(db_session, test_company.id)
    await db_session.commit()
    headers = get_auth_headers(company_admin_user)
    resp = await client.post(
        "/api/v1/enterprise/integrations",
        headers=headers,
        json={
            "name": "Blocked",
            "endpoint_url": "http://127.0.0.1/hooks/ivap",
        },
    )
    assert resp.status_code == 400
    detail = (resp.json().get("detail") or "").lower()
    assert "private" in detail or "not allowed" in detail or "reserved" in detail


@pytest.mark.asyncio
async def test_create_kafka_integration_topic(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    await rbac_service.ensure_system_roles(db_session, test_company.id)
    await db_session.commit()
    headers = get_auth_headers(company_admin_user)
    resp = await client.post(
        "/api/v1/enterprise/integrations",
        headers=headers,
        json={
            "name": "Partner Kafka",
            "endpoint_url": "partner.ivap.events",
            "transport_type": "kafka_topic",
            "transport_config": {"partition_key_path": "event.id"},
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["transport_type"] == "kafka_topic"
    assert body["endpoint_url"] == "partner.ivap.events"
    assert body["transport_config"]["partition_key_path"] == "event.id"


@pytest.mark.asyncio
async def test_create_kafka_integration_rejects_invalid_topic(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    await rbac_service.ensure_system_roles(db_session, test_company.id)
    await db_session.commit()
    headers = get_auth_headers(company_admin_user)
    resp = await client.post(
        "/api/v1/enterprise/integrations",
        headers=headers,
        json={
            "name": "Bad topic",
            "endpoint_url": "bad topic name",
            "transport_type": "kafka_topic",
        },
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_create_http_multipart_integration(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    await rbac_service.ensure_system_roles(db_session, test_company.id)
    await db_session.commit()
    headers = get_auth_headers(company_admin_user)
    resp = await client.post(
        "/api/v1/enterprise/integrations",
        headers=headers,
        json={
            "name": "Multipart partner",
            "endpoint_url": "https://example.com/hooks/multipart",
            "media_delivery_mode": "http_multipart",
        },
    )
    assert resp.status_code == 201
    assert resp.json()["media_delivery_mode"] == "http_multipart"


@pytest.mark.asyncio
async def test_create_s3_media_rejected_without_flag(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
    monkeypatch,
):
    monkeypatch.delenv("ENABLE_INTEGRATION_S3_MEDIA", raising=False)
    monkeypatch.delenv("INTEGRATION_S3_BUCKET", raising=False)
    await rbac_service.ensure_system_roles(db_session, test_company.id)
    await db_session.commit()
    headers = get_auth_headers(company_admin_user)
    resp = await client.post(
        "/api/v1/enterprise/integrations",
        headers=headers,
        json={
            "name": "S3 partner",
            "endpoint_url": "https://example.com/hooks/s3",
            "media_delivery_mode": "s3_presigned",
        },
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_integrations_crud(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    await rbac_service.ensure_system_roles(db_session, test_company.id)
    await db_session.commit()
    headers = get_auth_headers(company_admin_user)

    create = await client.post(
        "/api/v1/enterprise/integrations",
        headers=headers,
        json={
            "name": "Partner webhook",
            "endpoint_url": "https://example.com/hooks/ivap",
            "enabled": True,
            "auth_type": "none",
            "payload_mode": "canonical_v1",
            "event_filter": {"severities": ["high"]},
            "timeout_seconds": 15,
            "max_attempts": 6,
            "backoff_seconds": 3,
        },
    )
    assert create.status_code == 201
    body = create.json()
    assert body["name"] == "Partner webhook"
    assert body["timeout_seconds"] == 15
    integration_id = body["id"]

    listed = await client.get(
        "/api/v1/enterprise/integrations",
        headers=headers,
        params={"include_disabled": "true"},
    )
    assert listed.status_code == 200
    assert any(row["id"] == integration_id for row in listed.json())

    get_one = await client.get(
        f"/api/v1/enterprise/integrations/{integration_id}",
        headers=headers,
    )
    assert get_one.status_code == 200
    assert get_one.json()["id"] == integration_id
    assert get_one.json()["transport_type"] == "http_webhook"
    assert get_one.json()["media_delivery_mode"] == "url"

    patch = await client.patch(
        f"/api/v1/enterprise/integrations/{integration_id}",
        headers=headers,
        json={"name": "Partner webhook v2"},
    )
    assert patch.status_code == 200
    assert patch.json()["name"] == "Partner webhook v2"

    delete = await client.delete(
        f"/api/v1/enterprise/integrations/{integration_id}",
        headers=headers,
    )
    assert delete.status_code == 204


@pytest.mark.asyncio
async def test_list_integration_templates(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    await rbac_service.ensure_system_roles(db_session, test_company.id)
    await db_session.commit()
    headers = get_auth_headers(company_admin_user)
    resp = await client.get(
        "/api/v1/enterprise/integrations/templates", headers=headers
    )
    assert resp.status_code == 200
    codes = {row["code"] for row in resp.json()}
    assert codes == {
        "attendance",
        "gate_open",
        "blacklist",
        "people_count",
        "box_count",
    }
    attendance = next(row for row in resp.json() if row["code"] == "attendance")
    assert attendance["payload_mode"] == "mapped_v1"
    assert (
        attendance["mapping_profile"]["field_map"]["employee_id"] == "facts.person_id"
    )


@pytest.mark.asyncio
async def test_normal_user_cannot_create_integration(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    normal_user: User,
):
    await rbac_service.ensure_system_roles(db_session, test_company.id)
    await db_session.commit()
    headers = get_auth_headers(normal_user)
    resp = await client.post(
        "/api/v1/enterprise/integrations",
        headers=headers,
        json={
            "name": "Blocked",
            "endpoint_url": "https://example.com/hooks/blocked",
        },
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_integrations_api_rejects_when_flag_disabled(
    client: AsyncClient,
    company_admin_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("ENABLE_DATA_INTEGRATION", "0")
    headers = get_auth_headers(company_admin_user)
    resp = await client.get("/api/v1/enterprise/integrations", headers=headers)
    assert resp.status_code == 400
    assert "disabled" in (resp.json().get("detail") or "").lower()


@pytest.mark.asyncio
async def test_retry_integration_delivery_api(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    await rbac_service.ensure_system_roles(db_session, test_company.id)

    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        name="Int Cam",
        stream_url="rtsp://example/stream",
        protocol="rtsp",
    )
    model = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="YOLO",
        model_type="yolov8",
        file_path="/app/models_store/yolov8n.pt",
        version="1",
        config=None,
    )
    pipeline = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=model.id,
        status="stopped",
        ai_config={},
    )
    endpoint = IntegrationEndpoint(
        id=uuid4(),
        company_id=test_company.id,
        name="Retry target",
        endpoint_url="https://example.com/hook",
        enabled=True,
    )
    event = Event(
        id=uuid4(),
        company_id=test_company.id,
        pipeline_id=pipeline.id,
        camera_id=cam.id,
        event_type="yolov8_detection",
        payload={"detections": []},
        severity="info",
    )
    delivery = IntegrationDelivery(
        id=uuid4(),
        company_id=test_company.id,
        integration_endpoint_id=endpoint.id,
        event_id=event.id,
        status="failed",
        attempt_count=3,
        error_detail="timeout",
    )
    db_session.add_all([cam, model, pipeline, endpoint, event, delivery])
    await db_session.commit()

    headers = get_auth_headers(company_admin_user)
    resp = await client.post(
        f"/api/v1/enterprise/integrations/deliveries/{delivery.id}/retry",
        headers=headers,
        json={},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "pending"
    assert body["attempt_count"] == 0
    assert body["error_detail"] is None
