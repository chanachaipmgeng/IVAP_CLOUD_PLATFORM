"""SSO OIDC env IdP + JIT provisioning with mocked discovery/token/userinfo."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.governance import SsoProvider
from app.models.tenant import Company
from app.models.user import User
from app.services import sso_service


class _FakeResp:
    def __init__(self, status_code: int, payload: dict):
        self.status_code = status_code
        self._payload = payload
        self.text = str(payload)

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def _mock_idp_client(*, email: str, name: str = "User"):
    oidc_meta = {
        "authorization_endpoint": "https://idp.example.com/authorize",
        "token_endpoint": "https://idp.example.com/token",
        "userinfo_endpoint": "https://idp.example.com/userinfo",
    }

    async def _fake_get(url, **kwargs):
        if url.endswith("openid-configuration"):
            return _FakeResp(200, oidc_meta)
        if url.endswith("/userinfo"):
            return _FakeResp(200, {"email": email, "name": name})
        return _FakeResp(404, {})

    async def _fake_post(url, **kwargs):
        return _FakeResp(200, {"access_token": "idp-access"})

    fake_client = MagicMock()
    fake_client.__aenter__ = AsyncMock(return_value=fake_client)
    fake_client.__aexit__ = AsyncMock(return_value=None)
    fake_client.get = AsyncMock(side_effect=_fake_get)
    fake_client.post = AsyncMock(side_effect=_fake_post)
    return fake_client


@pytest.mark.asyncio
async def test_env_sso_discover_and_jit_callback(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    monkeypatch,
):
    monkeypatch.setenv("ENABLE_SSO_LOGIN", "1")
    monkeypatch.setenv("OIDC_ISSUER", "https://idp.example.com")
    monkeypatch.setenv("OIDC_CLIENT_ID", "env-client")
    monkeypatch.setenv("OIDC_CLIENT_SECRET", "env-secret")
    monkeypatch.setenv("OIDC_JIT_COMPANY_ID", str(test_company.id))
    monkeypatch.setenv("OIDC_JIT_DEFAULT_ROLE", "user")
    monkeypatch.setenv("OIDC_EMAIL_DOMAINS", "acmemfg.com")
    from app.core.config import get_settings

    get_settings.cache_clear()

    discover = await client.get(
        "/api/v1/auth/sso/discover",
        params={"email": "newhire@acmemfg.com"},
    )
    assert discover.status_code == 200
    body = discover.json()
    assert any(row["id"] == str(sso_service.ENV_PROVIDER_ID) for row in body)

    with patch(
        "app.services.sso_service.httpx.AsyncClient",
        return_value=_mock_idp_client(email="newhire@acmemfg.com", name="New Hire"),
    ):
        start = await client.get(
            f"/api/v1/auth/sso/{sso_service.ENV_PROVIDER_ID}/start",
            params={"email": "newhire@acmemfg.com"},
            follow_redirects=False,
        )
        assert start.status_code == 302
        loc = start.headers["location"]
        assert "idp.example.com/authorize" in loc
        state = parse_qs(urlparse(loc).query)["state"][0]

        cb = await client.get(
            "/api/v1/auth/sso/callback",
            params={"code": "auth-code", "state": state},
            follow_redirects=False,
        )
        assert cb.status_code == 302
        assert "access_token=" in cb.headers["location"]

    result = await db_session.execute(
        select(User).where(
            User.email == "newhire@acmemfg.com",
            User.company_id == test_company.id,
        )
    )
    user = result.scalar_one_or_none()
    assert user is not None
    assert user.full_name == "New Hire"
    assert user.role == "user"

    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_sso_callback_without_jit_rejects_unknown(
    client: AsyncClient,
    db_session: AsyncSession,
    test_company: Company,
    monkeypatch,
):
    monkeypatch.setenv("ENABLE_SSO_LOGIN", "1")
    provider = SsoProvider(
        id=uuid4(),
        company_id=test_company.id,
        name="No JIT",
        provider_type="oidc",
        is_active=True,
        config={
            "issuer_url": "https://idp.example.com",
            "client_id": "c",
            "client_secret": "s",
            "email_domains": ["acmemfg.com"],
            "jit_provisioning": False,
        },
    )
    db_session.add(provider)
    await db_session.commit()

    with patch(
        "app.services.sso_service.httpx.AsyncClient",
        return_value=_mock_idp_client(email="ghost@acmemfg.com", name="Ghost"),
    ):
        start = await client.get(
            f"/api/v1/auth/sso/{provider.id}/start",
            follow_redirects=False,
        )
        assert start.status_code == 302
        state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]
        cb = await client.get(
            "/api/v1/auth/sso/callback",
            params={"code": "c", "state": state},
            follow_redirects=False,
        )
        assert cb.status_code == 403


@pytest.mark.asyncio
async def test_sessions_list_and_revoke(
    client: AsyncClient,
    company_admin_user: User,
):
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": company_admin_user.email, "password": "password123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    auth = {"Authorization": f"Bearer {token}"}

    listed = await client.get("/api/v1/auth/sessions", headers=auth)
    assert listed.status_code == 200
    items = listed.json()["items"]
    assert len(items) >= 1
    jti = items[0]["jti"]

    rev = await client.delete(f"/api/v1/auth/sessions/{jti}", headers=auth)
    assert rev.status_code == 204

    me = await client.get("/api/v1/auth/me", headers=auth)
    assert me.status_code == 401


@pytest.mark.asyncio
async def test_revoke_all_sessions(client: AsyncClient, company_admin_user: User):
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": company_admin_user.email, "password": "password123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    auth = {"Authorization": f"Bearer {token}"}

    rev = await client.delete("/api/v1/auth/sessions", headers=auth)
    assert rev.status_code == 204
    me = await client.get("/api/v1/auth/me", headers=auth)
    assert me.status_code == 401
