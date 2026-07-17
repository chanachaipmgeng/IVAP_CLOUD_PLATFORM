"""Enterprise export worker + SSO discover tests."""

from __future__ import annotations

import json
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.governance import DataExportJob, SsoProvider
from app.models.tenant import Company
from app.models.user import User
from app.services.data_export_runner import run_export_job
from app.services.redis_service import EXPORT_QUEUE_KEY
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_run_export_users_writes_json(
    db_session: AsyncSession,
    test_company: Company,
    company_admin_user: User,
    tmp_path,
    monkeypatch,
):
    monkeypatch.setenv("EXPORTS_DIR", str(tmp_path))

    job = DataExportJob(
        id=uuid4(),
        company_id=test_company.id,
        requested_by_user_id=company_admin_user.id,
        export_type="users",
        status="running",
    )
    db_session.add(job)
    await db_session.flush()

    file_path = await run_export_job(db_session, job)
    assert file_path.startswith(f"/exports/{test_company.id}/")
    assert file_path.endswith(".json")

    disk = tmp_path / str(test_company.id) / f"{job.id}.json"
    assert disk.is_file()
    payload = json.loads(disk.read_text(encoding="utf-8"))
    assert any(row["email"] == company_admin_user.email for row in payload)


@pytest.mark.asyncio
async def test_create_export_job_enqueues_redis(
    client: AsyncClient,
    company_admin_user: User,
):
    from tests import conftest as conf

    conf._fake_redis._data.pop(EXPORT_QUEUE_KEY, None)
    headers = get_auth_headers(company_admin_user)
    resp = await client.post(
        "/api/v1/enterprise/export-jobs",
        headers=headers,
        json={"export_type": "users"},
    )
    assert resp.status_code == 201
    q = conf._fake_redis._data.get(EXPORT_QUEUE_KEY, [])
    assert q
    raw = q[-1]
    if isinstance(raw, bytes):
        raw = raw.decode()
    assert raw == resp.json()["id"]


@pytest.mark.asyncio
async def test_sso_discover_disabled_returns_empty(client: AsyncClient, monkeypatch):
    monkeypatch.delenv("ENABLE_SSO_LOGIN", raising=False)
    resp = await client.get(
        "/api/v1/auth/sso/discover",
        params={"email": "user@acmemfg.com"},
    )
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_sso_discover_matches_email_domain(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    monkeypatch,
):
    monkeypatch.setenv("ENABLE_SSO_LOGIN", "1")

    provider = SsoProvider(
        id=uuid4(),
        company_id=test_company.id,
        name="Acme OIDC",
        provider_type="oidc",
        is_active=True,
        config={
            "issuer_url": "https://idp.example.com",
            "client_id": "test-client",
            "email_domains": ["acmemfg.com"],
        },
    )
    db_session.add(provider)
    await db_session.commit()

    resp = await client.get(
        "/api/v1/auth/sso/discover",
        params={"email": "user@acmemfg.com"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 1
    assert body[0]["name"] == "Acme OIDC"
    assert body[0]["provider_type"] == "oidc"


@pytest.mark.asyncio
async def test_sso_provider_update_and_delete(
    client: AsyncClient,
    company_admin_user: User,
):
    headers = get_auth_headers(company_admin_user)
    create = await client.post(
        "/api/v1/enterprise/sso-providers",
        headers=headers,
        json={
            "name": "Original OIDC",
            "provider_type": "oidc",
            "is_active": False,
            "config": {
                "issuer_url": "https://idp.example.com",
                "client_id": "cid",
                "client_secret": "secret1",
                "email_domains": ["acmemfg.com"],
            },
        },
    )
    assert create.status_code == 201
    pid = create.json()["id"]

    update = await client.put(
        f"/api/v1/enterprise/sso-providers/{pid}",
        headers=headers,
        json={
            "name": "Updated OIDC",
            "is_active": True,
            "config": {"client_id": "cid2"},
        },
    )
    assert update.status_code == 200
    body = update.json()
    assert body["name"] == "Updated OIDC"
    assert body["is_active"] is True
    assert body["config"]["client_id"] == "cid2"
    assert body["config"]["client_secret"] == "secret1"

    delete = await client.delete(
        f"/api/v1/enterprise/sso-providers/{pid}",
        headers=headers,
    )
    assert delete.status_code == 204

    missing = await client.put(
        f"/api/v1/enterprise/sso-providers/{pid}",
        headers=headers,
        json={"name": "Nope"},
    )
    assert missing.status_code == 404
