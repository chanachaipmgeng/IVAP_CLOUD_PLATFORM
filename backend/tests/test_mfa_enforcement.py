"""MFA enrollment policy: who is forced to enroll, and what a token that owes
an enrollment is still allowed to do."""

from typing import ClassVar

import pytest

from app.core.config import get_settings
from app.core.totp import otpauth_qr_svg, otpauth_url, totp_at
from app.services import mfa_policy_service
from tests.conftest import get_auth_headers


@pytest.fixture
def platform_floor(monkeypatch):
    """Set MFA_REQUIRED_ROLES for one test (settings are LRU-cached)."""

    def _set(roles: str):
        monkeypatch.setattr(get_settings(), "MFA_REQUIRED_ROLES", roles, raising=False)

    yield _set
    monkeypatch.setattr(get_settings(), "MFA_REQUIRED_ROLES", "", raising=False)


# ── policy resolution ──


def test_platform_floor_parsed_and_filtered(platform_floor):
    platform_floor(" company_admin , SUPERADMIN , not_a_role ")
    assert mfa_policy_service.platform_required_roles() == {
        "company_admin",
        "superadmin",
    }


def test_tenant_policy_adds_to_floor_but_cannot_drop_below_it(platform_floor):
    platform_floor("superadmin")

    class _Settings:
        security_policy: ClassVar[dict] = {"mfa_required_roles": ["company_admin"]}

    assert mfa_policy_service.effective_required_roles(_Settings()) == {
        "superadmin",
        "company_admin",
    }

    class _Empty:
        security_policy: ClassVar[dict] = {"mfa_required_roles": []}

    # Tenant cleared its own list — the floor still stands.
    assert mfa_policy_service.effective_required_roles(_Empty()) == {"superadmin"}


def test_merge_drops_unknown_roles_and_none_clears():
    merged = mfa_policy_service.merge_security_policy_update(
        {"mfa_required_roles": ["viewer"]}, ["company_admin", "bogus", "COMPANY_ADMIN"]
    )
    assert merged == {"mfa_required_roles": ["company_admin"]}
    assert mfa_policy_service.merge_security_policy_update(merged, None) == {}


# ── enforcement ──


@pytest.mark.asyncio
async def test_login_flags_setup_required_and_token_is_restricted(
    client, company_admin_user, platform_floor
):
    platform_floor("company_admin")

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": company_admin_user.email, "password": "password123"},
    )
    assert login.status_code == 200
    body = login.json()
    assert body["mfa_setup_required"] is True

    headers = {"Authorization": f"Bearer {body['access_token']}"}

    # Ordinary API traffic is refused with a machine-readable marker...
    blocked = await client.get("/api/v1/cameras", headers=headers)
    assert blocked.status_code == 403
    assert blocked.json()["detail"] == "MFA_ENROLLMENT_REQUIRED"

    # ...but everything needed to enroll (and to leave) stays open.
    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 200
    setup = await client.post("/api/v1/auth/mfa/setup", headers=headers)
    assert setup.status_code == 200

    # Enrolling clears the claim on the next token issue.
    enable = await client.post(
        "/api/v1/auth/mfa/enable",
        headers=headers,
        json={"code": totp_at(setup.json()["secret"])},
    )
    assert enable.status_code == 200

    relogin = await client.post(
        "/api/v1/auth/login",
        json={
            "email": company_admin_user.email,
            "password": "password123",
            "otp_code": totp_at(setup.json()["secret"]),
        },
    )
    assert relogin.status_code == 200
    assert relogin.json()["mfa_setup_required"] is False
    fresh = {"Authorization": f"Bearer {relogin.json()['access_token']}"}
    assert (await client.get("/api/v1/cameras", headers=fresh)).status_code == 200


@pytest.mark.asyncio
async def test_unaffected_role_is_not_restricted(client, normal_user, platform_floor):
    platform_floor("company_admin")
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": normal_user.email, "password": "password123"},
    )
    assert login.json()["mfa_setup_required"] is False
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert (await client.get("/api/v1/cameras", headers=headers)).status_code == 200


@pytest.mark.asyncio
async def test_required_user_cannot_disable_mfa(
    client, company_admin_user, platform_floor
):
    headers = get_auth_headers(company_admin_user)
    setup = await client.post("/api/v1/auth/mfa/setup", headers=headers)
    secret = setup.json()["secret"]
    await client.post(
        "/api/v1/auth/mfa/enable", headers=headers, json={"code": totp_at(secret)}
    )

    # Only once the policy applies does self-disable become forbidden.
    platform_floor("company_admin")
    denied = await client.post(
        "/api/v1/auth/mfa/disable", headers=headers, json={"code": totp_at(secret)}
    )
    assert denied.status_code == 403

    platform_floor("")
    allowed = await client.post(
        "/api/v1/auth/mfa/disable", headers=headers, json={"code": totp_at(secret)}
    )
    assert allowed.status_code == 200


# ── tenant policy endpoint ──


@pytest.mark.asyncio
async def test_tenant_can_require_more_roles_via_settings(client, company_admin_user):
    headers = get_auth_headers(company_admin_user)

    resp = await client.put(
        "/api/v1/settings/security-policy",
        headers=headers,
        json={"mfa_required_roles": ["manager", "nope"]},
    )
    assert resp.status_code == 200
    assert resp.json()["mfa_required_roles"] == ["manager"]

    read = await client.get("/api/v1/settings/security-policy", headers=headers)
    assert read.json()["mfa_required_roles"] == ["manager"]
    assert read.json()["platform_required_roles"] == []


# ── QR ──


def test_setup_returns_scannable_qr_svg():
    url = otpauth_url("JBSWY3DPEHPK3PXP", "user@example.com")
    svg = otpauth_qr_svg(url)
    assert svg.startswith("<svg")
    assert "path" in svg


@pytest.mark.asyncio
async def test_mfa_setup_endpoint_includes_qr(client, normal_user):
    resp = await client.post(
        "/api/v1/auth/mfa/setup", headers=get_auth_headers(normal_user)
    )
    assert resp.status_code == 200
    assert resp.json()["qr_svg"].startswith("<svg")
