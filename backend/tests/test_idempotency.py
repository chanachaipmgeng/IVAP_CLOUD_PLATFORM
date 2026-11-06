"""Idempotency-Key middleware (Phase D3).

A repeated mutating request carrying the same Idempotency-Key replays the first
response instead of producing a second side effect. Critical paths covered:
API-key mint, pipeline create, and event acknowledge (handle).
"""

from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event
from app.models.user import User
from app.models.vision import AIModel, Camera, Pipeline
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_repeated_key_replays_first_response(
    client: AsyncClient, company_admin_user: User
):
    headers = {**get_auth_headers(company_admin_user), "Idempotency-Key": "abc-123"}

    first = await client.post(
        "/api/v1/api-keys", headers=headers, json={"name": "Idem Key"}
    )
    assert first.status_code == 201
    second = await client.post(
        "/api/v1/api-keys", headers=headers, json={"name": "Idem Key"}
    )
    assert second.status_code == 201

    # Same resource returned (no second key minted) + replay marker on the retry.
    assert first.json()["id"] == second.json()["id"]
    assert first.json()["raw_key"] == second.json()["raw_key"]
    assert second.headers.get("Idempotency-Replayed") == "true"
    assert first.headers.get("Idempotency-Replayed") is None


@pytest.mark.asyncio
async def test_different_keys_are_independent(
    client: AsyncClient, company_admin_user: User
):
    base = get_auth_headers(company_admin_user)
    a = await client.post(
        "/api/v1/api-keys",
        headers={**base, "Idempotency-Key": "k1"},
        json={"name": "A"},
    )
    b = await client.post(
        "/api/v1/api-keys",
        headers={**base, "Idempotency-Key": "k2"},
        json={"name": "B"},
    )
    assert a.json()["id"] != b.json()["id"]


@pytest.mark.asyncio
async def test_no_key_means_no_idempotency(
    client: AsyncClient, company_admin_user: User
):
    headers = get_auth_headers(company_admin_user)
    a = await client.post("/api/v1/api-keys", headers=headers, json={"name": "X"})
    b = await client.post("/api/v1/api-keys", headers=headers, json={"name": "X"})
    # Without a key, each request is a distinct create.
    assert a.json()["id"] != b.json()["id"]


@pytest.mark.asyncio
async def test_pipeline_create_idempotency_replays(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        name="Idem Cam",
        stream_url="rtsp://x",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="Idem Det",
        model_type="yolov8",
        file_path="/app/models_store/yolov8n.pt",
    )
    db_session.add_all([cam, mdl])
    await db_session.commit()

    headers = {
        **get_auth_headers(company_admin_user),
        "Idempotency-Key": "pipe-create-1",
    }
    body = {
        "camera_id": str(cam.id),
        "model_id": str(mdl.id),
        "name": "Idem Pipeline",
        "ai_config": {"target_fps": 8},
    }
    first = await client.post("/api/v1/pipelines", headers=headers, json=body)
    assert first.status_code == 201
    second = await client.post("/api/v1/pipelines", headers=headers, json=body)
    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert second.headers.get("Idempotency-Replayed") == "true"


@pytest.mark.asyncio
async def test_event_handle_idempotency_replays(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company,
    company_admin_user: User,
):
    cam = Camera(
        id=uuid4(),
        company_id=test_company.id,
        name="Handle Cam",
        stream_url="rtsp://x",
        protocol="rtsp",
    )
    mdl = AIModel(
        id=uuid4(),
        company_id=test_company.id,
        name="Handle Det",
        model_type="yolo",
        file_path="y.pt",
    )
    pipe = Pipeline(
        id=uuid4(),
        company_id=test_company.id,
        camera_id=cam.id,
        model_id=mdl.id,
        ai_config={"target_fps": 5},
        status="stopped",
        is_active=False,
    )
    ev = Event(
        pipeline_id=pipe.id,
        camera_id=cam.id,
        company_id=test_company.id,
        event_type="ppe_violation",
        payload={"label": "no_helmet"},
        status="pending",
    )
    db_session.add_all([cam, mdl, pipe, ev])
    await db_session.commit()
    await db_session.refresh(ev)

    headers = {
        **get_auth_headers(company_admin_user),
        "Idempotency-Key": f"evt-handle-{ev.id}",
    }
    body = {"status": "handled"}
    first = await client.put(
        f"/api/v1/events/{ev.id}/handle", headers=headers, json=body
    )
    assert first.status_code == 200
    assert first.json()["status"] == "handled"
    second = await client.put(
        f"/api/v1/events/{ev.id}/handle", headers=headers, json=body
    )
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    assert second.headers.get("Idempotency-Replayed") == "true"
