"""Auth refresh token + session policy tests."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token, decode_refresh_token
from app.models.tenant import Company
from app.models.user import User
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_login_returns_refresh_token(
    client: AsyncClient,
    normal_user: User,
):
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": normal_user.email, "password": "password123"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body.get("refresh_token")
    refresh_payload = decode_refresh_token(body["refresh_token"])
    assert refresh_payload is not None
    assert refresh_payload["typ"] == "refresh"
    assert refresh_payload["sub"] == str(normal_user.id)


@pytest.mark.asyncio
async def test_refresh_issues_new_access_token(
    client: AsyncClient,
    normal_user: User,
):
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": normal_user.email, "password": "password123"},
    )
    refresh_token = login.json()["refresh_token"]

    resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["access_token"]
    payload = decode_access_token(body["access_token"])
    assert payload is not None
    assert payload.get("typ") == "access"
    assert body.get("refresh_token")


@pytest.mark.asyncio
async def test_refresh_rejects_access_token(
    client: AsyncClient,
    normal_user: User,
):
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": normal_user.email, "password": "password123"},
    )
    resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": login.json()["access_token"]},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_session_policy_for_authenticated_user(
    client: AsyncClient,
    normal_user: User,
):
    headers = get_auth_headers(normal_user)
    resp = await client.get("/api/v1/auth/session-policy", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["idle_timeout_minutes"] >= 5
    assert data["access_token_expire_minutes"] >= 1
    assert "refresh_token_enabled" in data


@pytest.mark.asyncio
async def test_update_session_policy(
    client: AsyncClient,
    company_admin_user: User,
    db_session: AsyncSession,
    test_company: Company,
):
    headers = get_auth_headers(company_admin_user)
    resp = await client.put(
        "/api/v1/settings/session-policy",
        headers=headers,
        json={"idle_timeout_minutes": 45, "idle_warning_lead_minutes": 5},
    )
    assert resp.status_code == 200
    policy = resp.json().get("session_policy") or {}
    assert policy.get("idle_timeout_minutes") == 45

    session = await client.get("/api/v1/auth/session-policy", headers=headers)
    assert session.status_code == 200
    assert session.json()["idle_timeout_minutes"] == 45


@pytest.mark.asyncio
async def test_system_features_includes_auth_timing(client: AsyncClient):
    resp = await client.get("/api/v1/system/features")
    assert resp.status_code == 200
    data = resp.json()
    assert data["access_token_expire_minutes"] >= 1
    assert "refresh_token_enabled" in data
    assert data["default_session_idle_timeout_minutes"] >= 5
