"""TOTP MFA flow + password policy (P1 hardening)."""

import pytest

from app.core.totp import totp_at, verify_totp
from tests.conftest import get_auth_headers


def _code_for(secret: str) -> str:
    return totp_at(secret)


@pytest.mark.asyncio
async def test_totp_roundtrip_and_rejects():
    from app.core.totp import generate_secret

    secret = generate_secret()
    assert verify_totp(secret, totp_at(secret))
    assert not verify_totp(secret, "000000") or totp_at(secret) == "000000"
    assert not verify_totp(secret, "abcdef")
    assert not verify_totp(secret, None)


@pytest.mark.asyncio
async def test_mfa_full_flow(client, normal_user):
    headers = get_auth_headers(normal_user)

    # 1. Setup returns a secret; MFA is not yet active.
    setup = await client.post("/api/v1/auth/mfa/setup", headers=headers)
    assert setup.status_code == 200
    secret = setup.json()["secret"]
    assert setup.json()["otpauth_url"].startswith("otpauth://totp/")

    login_plain = await client.post(
        "/api/v1/auth/login",
        json={"email": normal_user.email, "password": "password123"},
    )
    assert login_plain.status_code == 200  # not enabled yet

    # 2. Enable with a wrong code fails; with the real code succeeds.
    bad = await client.post(
        "/api/v1/auth/mfa/enable", headers=headers, json={"code": "000000"}
    )
    if _code_for(secret) != "000000":
        assert bad.status_code == 400

    ok = await client.post(
        "/api/v1/auth/mfa/enable", headers=headers, json={"code": _code_for(secret)}
    )
    assert ok.status_code == 200
    assert ok.json()["mfa_enabled"] is True

    # 3. Password alone is no longer enough.
    no_code = await client.post(
        "/api/v1/auth/login",
        json={"email": normal_user.email, "password": "password123"},
    )
    assert no_code.status_code == 401
    assert "mfa" in no_code.json()["detail"].lower()

    wrong_code = await client.post(
        "/api/v1/auth/login",
        json={
            "email": normal_user.email,
            "password": "password123",
            "otp_code": "999999",
        },
    )
    if _code_for(secret) != "999999":
        assert wrong_code.status_code == 401

    with_code = await client.post(
        "/api/v1/auth/login",
        json={
            "email": normal_user.email,
            "password": "password123",
            "otp_code": _code_for(secret),
        },
    )
    assert with_code.status_code == 200
    assert with_code.json()["access_token"]

    # 4. Disable with a valid code → password-only login works again.
    disabled = await client.post(
        "/api/v1/auth/mfa/disable", headers=headers, json={"code": _code_for(secret)}
    )
    assert disabled.status_code == 200
    assert disabled.json()["mfa_enabled"] is False

    plain_again = await client.post(
        "/api/v1/auth/login",
        json={"email": normal_user.email, "password": "password123"},
    )
    assert plain_again.status_code == 200


@pytest.mark.asyncio
async def test_password_policy_blocks_common_passwords(
    client, superadmin_user, test_company
):
    headers = get_auth_headers(superadmin_user)
    resp = await client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "email": "weakpw@test-corp.com",
            "password": "password123",
            "full_name": "Weak PW",
            "role": "user",
            "company_id": str(test_company.id),
        },
    )
    assert resp.status_code == 422
    assert "common" in resp.text.lower()


@pytest.mark.asyncio
async def test_password_policy_allows_strong_password(
    client, superadmin_user, test_company
):
    headers = get_auth_headers(superadmin_user)
    resp = await client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "email": "strongpw@test-corp.com",
            "password": "Correct-Horse-42-Staple",
            "full_name": "Strong PW",
            "role": "user",
            "company_id": str(test_company.id),
        },
    )
    assert resp.status_code == 201


@pytest.mark.asyncio
async def test_change_password_rejects_common_password(client, normal_user):
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": normal_user.email, "password": "password123"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    resp = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"old_password": "password123", "new_password": "qwerty123"},
    )
    assert resp.status_code == 422
