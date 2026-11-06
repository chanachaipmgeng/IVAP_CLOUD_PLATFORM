"""P0 security hardening tests: strict typ, jti revocation, refresh rotation,
logout, password-change session revocation, and account lockout."""

import asyncio
from datetime import UTC, datetime, timedelta

import jwt as pyjwt
import pytest

from app.core.config import get_settings
from app.core.security import create_refresh_token
from tests.conftest import get_auth_headers


def _raw_token(payload: dict) -> str:
    settings = get_settings()
    return pyjwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


@pytest.mark.asyncio
async def test_token_without_typ_is_rejected(client, normal_user):
    token = _raw_token(
        {
            "sub": str(normal_user.id),
            "company_id": str(normal_user.company_id),
            "role": normal_user.role,
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        }
    )
    resp = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_refresh_token_cannot_be_used_as_access_token(client, normal_user):
    refresh = create_refresh_token(normal_user.id, normal_user.company_id)
    resp = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {refresh}"}
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_logout_revokes_access_token(client, normal_user):
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": normal_user.email, "password": "password123"},
    )
    assert login.status_code == 200
    tokens = login.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    me = await client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200

    out = await client.post(
        "/api/v1/auth/logout",
        headers=headers,
        json={"refresh_token": tokens.get("refresh_token")},
    )
    assert out.status_code == 204

    me_after = await client.get("/api/v1/auth/me", headers=headers)
    assert me_after.status_code == 401

    # The revoked refresh token must not mint new sessions either.
    if tokens.get("refresh_token"):
        refreshed = await client.post(
            "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
        )
        assert refreshed.status_code == 401


@pytest.mark.asyncio
async def test_refresh_rotation_old_token_single_use(client, normal_user):
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": normal_user.email, "password": "password123"},
    )
    first_refresh = login.json()["refresh_token"]
    assert first_refresh

    rotated = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": first_refresh}
    )
    assert rotated.status_code == 200
    second = rotated.json()
    assert second["refresh_token"] and second["refresh_token"] != first_refresh

    # The user-level cutoff has 1-second granularity (iat vs cutoff): let the
    # clock tick so tokens minted above are strictly older than the cutoff.
    await asyncio.sleep(1.1)

    # Replaying the rotated token fails and (reuse detection) kills every
    # session for the user, including the freshly issued access token.
    replay = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": first_refresh}
    )
    assert replay.status_code == 401

    me = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {second['access_token']}"},
    )
    assert me.status_code == 401


@pytest.mark.asyncio
async def test_change_password_revokes_existing_sessions(client, normal_user):
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": normal_user.email, "password": "password123"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # 1-second cutoff granularity — ensure the login token predates the change.
    await asyncio.sleep(1.1)

    changed = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"old_password": "password123", "new_password": "new-password-456"},
    )
    assert changed.status_code == 200

    me_after = await client.get("/api/v1/auth/me", headers=headers)
    assert me_after.status_code == 401

    # Re-login with the new password issues a working session again.
    relogin = await client.post(
        "/api/v1/auth/login",
        json={"email": normal_user.email, "password": "new-password-456"},
    )
    assert relogin.status_code == 200
    me_new = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {relogin.json()['access_token']}"},
    )
    assert me_new.status_code == 200


@pytest.mark.asyncio
async def test_account_lockout_after_repeated_failures(client, normal_user):
    settings = get_settings()
    for _ in range(settings.LOGIN_MAX_FAILED_ATTEMPTS):
        resp = await client.post(
            "/api/v1/auth/login",
            json={"email": normal_user.email, "password": "wrong-password"},
        )
        assert resp.status_code == 401

    # Even the correct password is refused while the lock is active.
    locked = await client.post(
        "/api/v1/auth/login",
        json={"email": normal_user.email, "password": "password123"},
    )
    assert locked.status_code == 403
    assert "locked" in locked.json()["detail"].lower()


@pytest.mark.asyncio
async def test_deactivated_user_sessions_are_revoked(
    client, db_session, company_admin_user, normal_user
):
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": normal_user.email, "password": "password123"},
    )
    user_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert (
        await client.get("/api/v1/auth/me", headers=user_headers)
    ).status_code == 200

    # 1-second cutoff granularity — ensure the token predates the deactivation.
    await asyncio.sleep(1.1)

    admin_headers = get_auth_headers(company_admin_user)
    resp = await client.delete(f"/api/v1/users/{normal_user.id}", headers=admin_headers)
    assert resp.status_code in (200, 204)

    me_after = await client.get("/api/v1/auth/me", headers=user_headers)
    assert me_after.status_code in (401, 403)
